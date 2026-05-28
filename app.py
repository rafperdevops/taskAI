"""
Analizador de Tareas con IA
Clase de Tecnología Web — 1 hora
"""

import json
import requests
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import os

# ─── Variables de entorno ────────────────────────────────────────────────────
load_dotenv()                                        # carga el archivo .env

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_URL     = os.getenv("OPENROUTER_URL", "https://openrouter.ai/api/v1/chat/completions")
MODEL              = os.getenv("MODEL", "openrouter/auto")

app = FastAPI(title="TaskAI Analyzer", version="1.0")


# ─── Schemas Pydantic ────────────────────────────────────────────────────────

class TareasRequest(BaseModel):
    tareas: list[str]

class TareaAnalizada(BaseModel):
    tarea: str
    prioridad: str           # Alta | Media | Baja
    tiempo_min: int
    notas: str

class AnalisisResponse(BaseModel):
    priorizadas: list[TareaAnalizada]
    resumen: str


# ─── Lógica de negocio (testeable de forma unitaria) ────────────────────────

def validar_tareas(tareas: list[str]) -> tuple[bool, str]:
    """Valida que la lista de tareas sea correcta."""
    if not tareas:
        return False, "La lista de tareas está vacía."
    if len(tareas) > 20:
        return False, "Máximo 20 tareas por análisis."
    for t in tareas:
        if len(t.strip()) < 3:
            return False, f"La tarea '{t}' es demasiado corta."
    return True, ""


def construir_prompt(tareas: list[str]) -> str:
    """Construye el prompt que se envía al LLM."""
    lista = "\n".join(f"- {t}" for t in tareas)
    return f"""Eres un asistente de productividad. Analiza estas tareas y devuelve SOLO un JSON válido con esta estructura:
{{
  "priorizadas": [
    {{"tarea": "...", "prioridad": "Alta|Media|Baja", "tiempo_min": 30, "notas": "..."}}
  ],
  "resumen": "Una frase con el consejo principal del día."
}}

Tareas:
{lista}

Responde ÚNICAMENTE con el JSON, sin texto adicional."""


def llamar_llm(prompt: str) -> dict:
    """
    Llama a OpenRouter y devuelve el JSON parseado.
    Lanza ValueError si la respuesta no es JSON válido.
    Lanza requests.HTTPError si la API falla.
    """
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "http://localhost:8000",
    }
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.3,
    }

    response = requests.post(OPENROUTER_URL, headers=headers, json=payload, timeout=20)
    response.raise_for_status()

    contenido = response.json()["choices"][0]["message"]["content"].strip()

    # Eliminar bloques de código si el modelo los incluye
    if contenido.startswith("```"):
        contenido = contenido.split("```")[1]
        if contenido.startswith("json"):
            contenido = contenido[4:]

    return json.loads(contenido)


# ─── Rutas FastAPI ───────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
def index():
    html = Path(__file__).parent / "index.html"
    return HTMLResponse(content=html.read_text(encoding="utf-8"))


@app.post("/analizar", response_model=AnalisisResponse)
def analizar(body: TareasRequest):
    # Limpiar entradas vacías
    tareas = [t.strip() for t in body.tareas if t.strip()]

    # Validar
    ok, error = validar_tareas(tareas)
    if not ok:
        raise HTTPException(status_code=400, detail=error)

    # Llamar al LLM
    prompt = construir_prompt(tareas)
    resultado = llamar_llm(prompt)

    return resultado


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
