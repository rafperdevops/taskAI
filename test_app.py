"""
Pruebas unitarias — Analizador de Tareas con IA
Ejecutar: pytest tests/test_app.py -v
"""

import json
import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from app import app, validar_tareas, construir_prompt, llamar_llm

client = TestClient(app)


# ══════════════════════════════════════════════════════════════
# 1. Tests de validación (sin red, sin LLM)
# ══════════════════════════════════════════════════════════════

class TestValidarTareas:

    def test_lista_vacia_es_invalida(self):
        ok, msg = validar_tareas([])
        assert ok is False
        assert "vacía" in msg

    def test_lista_valida(self):
        ok, _ = validar_tareas(["Reunión con el cliente", "Revisar PR", "Deploy staging"])
        assert ok is True

    def test_supera_maximo_de_tareas(self):
        tareas = [f"Tarea {i}" for i in range(21)]
        ok, msg = validar_tareas(tareas)
        assert ok is False
        assert "20" in msg

    def test_tarea_demasiado_corta(self):
        ok, msg = validar_tareas(["ok"])   # solo 2 caracteres
        assert ok is False
        assert "corta" in msg

    def test_exactamente_20_tareas_es_valido(self):
        tareas = [f"Tarea número {i}" for i in range(20)]
        ok, _ = validar_tareas(tareas)
        assert ok is True


# ══════════════════════════════════════════════════════════════
# 2. Tests de construcción de prompt
# ══════════════════════════════════════════════════════════════

class TestConstruirPrompt:

    def test_prompt_contiene_todas_las_tareas(self):
        tareas = ["Escribir tests", "Hacer deploy"]
        prompt = construir_prompt(tareas)
        assert "Escribir tests" in prompt
        assert "Hacer deploy" in prompt

    def test_prompt_pide_json(self):
        prompt = construir_prompt(["Tarea cualquiera"])
        assert "JSON" in prompt

    def test_prompt_contiene_estructura_esperada(self):
        prompt = construir_prompt(["Algo"])
        assert "priorizadas" in prompt
        assert "resumen" in prompt


# ══════════════════════════════════════════════════════════════
# 3. Tests de llamar_llm (con mock — sin red real)
# ══════════════════════════════════════════════════════════════

MOCK_RESPUESTA = {
    "priorizadas": [
        {"tarea": "Deploy", "prioridad": "Alta", "tiempo_min": 45, "notas": "Crítico para el cliente"}
    ],
    "resumen": "Enfocate primero en el deploy."
}

class TestLlamarLLM:

    @patch("app.requests.post")
    def test_parsea_respuesta_correctamente(self, mock_post):
        """El LLM devuelve JSON válido → se parsea sin error."""
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {
            "choices": [{"message": {"content": json.dumps(MOCK_RESPUESTA)}}]
        }
        mock_post.return_value = mock_resp

        resultado = llamar_llm("prompt de prueba")
        assert resultado["resumen"] == "Enfocate primero en el deploy."
        assert len(resultado["priorizadas"]) == 1

    @patch("app.requests.post")
    def test_maneja_json_con_bloques_de_codigo(self, mock_post):
        """El modelo a veces envuelve el JSON en ```json ... ```"""
        contenido = f"```json\n{json.dumps(MOCK_RESPUESTA)}\n```"
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {
            "choices": [{"message": {"content": contenido}}]
        }
        mock_post.return_value = mock_resp

        resultado = llamar_llm("prompt")
        assert "priorizadas" in resultado

    @patch("app.requests.post")
    def test_lanza_error_si_json_invalido(self, mock_post):
        """Si el LLM devuelve texto basura, debe lanzar ValueError."""
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {
            "choices": [{"message": {"content": "Esto no es JSON válido 😅"}}]
        }
        mock_post.return_value = mock_resp

        with pytest.raises((ValueError, json.JSONDecodeError)):
            llamar_llm("prompt")

    @patch("app.requests.post")
    def test_propaga_error_http(self, mock_post):
        """Si la API devuelve 401, debe propagarse el error."""
        import requests as req_module
        mock_resp = MagicMock()
        mock_resp.raise_for_status.side_effect = req_module.HTTPError("401 Unauthorized")
        mock_post.return_value = mock_resp

        with pytest.raises(req_module.HTTPError):
            llamar_llm("prompt")


# ══════════════════════════════════════════════════════════════
# 4. Tests de integración HTTP (TestClient de FastAPI)
# ══════════════════════════════════════════════════════════════

class TestRutas:

    def test_index_devuelve_200(self):
        r = client.get("/")
        assert r.status_code == 200

    def test_analizar_sin_tareas_devuelve_422(self):
        # FastAPI valida el schema con Pydantic antes de llegar al handler
        r = client.post("/analizar", json={})
        assert r.status_code == 422         # Unprocessable Entity

    def test_analizar_lista_vacia_devuelve_400(self):
        r = client.post("/analizar", json={"tareas": []})
        assert r.status_code == 400

    def test_analizar_con_tareas_vacias_devuelve_400(self):
        r = client.post("/analizar", json={"tareas": ["   ", ""]})
        assert r.status_code == 400

    @patch("app.llamar_llm", return_value=MOCK_RESPUESTA)
    def test_analizar_valido_llama_llm_y_devuelve_200(self, mock_llm):
        r = client.post("/analizar", json={"tareas": ["Deploy", "Reunión", "Code review"]})
        assert r.status_code == 200
        data = r.json()
        assert "priorizadas" in data
        assert "resumen" in data
        mock_llm.assert_called_once()   # el LLM fue invocado exactamente 1 vez
