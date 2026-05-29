# TaskAI Analyzer

Aplicación web que recibe una lista de tareas del día y las prioriza usando un modelo de lenguaje (LLM) a través de la API de [OpenRouter](https://openrouter.ai). El backend es FastAPI (Python) y el frontend es un único archivo HTML con CSS y JS vanilla.

## Arquitectura

```
index.html  ──fetch POST /analizar──►  FastAPI (app.py)  ──HTTP──►  OpenRouter API
                                                                         (LLM)
```

- **`app.py`** — servidor FastAPI con dos rutas: `GET /` sirve el HTML y `POST /analizar` llama al LLM.
- **`index.html`** — interfaz completa en un solo archivo (HTML + CSS + JS).
- **`test_app.py`** — suite de pruebas unitarias e integración con pytest.

## Requisitos

- Python 3.11+
- API key gratuita de OpenRouter → [openrouter.ai/keys](https://openrouter.ai/keys)

## Ejecución local

```bash
# 1. Clonar e instalar dependencias
git clone <repo-url>
cd proyecto-llm-python-web
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 2. Configurar variables de entorno
cp .env.example .env
# Editar .env y colocar tu OPENROUTER_API_KEY

# 3. Iniciar el servidor
python app.py
# Abrir http://localhost:8000
```

### Variables de entorno (`.env`)

| Variable | Descripción | Default |
|---|---|---|
| `OPENROUTER_API_KEY` | API key de OpenRouter | *(requerida)* |
| `OPENROUTER_URL` | Endpoint de la API | `https://openrouter.ai/api/v1/chat/completions` |
| `MODEL` | Modelo a usar | `mistralai/mistral-7b-instruct:free` |

### Correr los tests

```bash
pytest test_app.py -v
```

---

## Despliegue en VPS con dominio y SSL

### 1. Preparar la VPS

Acceder por SSH e instalar dependencias del sistema:

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3.11 python3.11-venv python3-pip nginx certbot python3-certbot-nginx git
```

### 2. Clonar y configurar la aplicación

```bash
cd /opt
sudo git clone <repo-url> taskai
sudo chown -R $USER:$USER /opt/taskai
cd /opt/taskai

python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
nano .env          # agregar OPENROUTER_API_KEY y cambiar MODEL si se desea
```

### 3. Crear el servicio systemd

Esto hace que la app arranque automáticamente y se reinicie si falla:

```bash
sudo nano /etc/systemd/system/taskai.service
```

Contenido del archivo:

```ini
  GNU nano 7.2                                       /etc/systemd/system/taskai.service                                                
[Unit]
Description=TaskAI Analyzer
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/taskAI
ExecStart=/home/ubuntu/taskAI/venv/bin/uvicorn app:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=5



[Install]
WantedBy=multi-user.target
```

Activar y arrancar el servicio:

```bash
sudo systemctl daemon-reload
sudo systemctl enable taskai
sudo systemctl start taskai
sudo systemctl status taskai   # verificar que esté Active (running)
```

### 4. Configurar Nginx como proxy inverso

```bash
sudo nano /etc/nginx/sites-available/taskai
```

Contenido inicial (HTTP, antes del SSL):

```nginx
server {
    listen 80;
    server_name tudominio.com www.tudominio.com;

    location / {
        proxy_pass         http://127.0.0.1:8000;
        proxy_set_header   Host $host;
        proxy_set_header   X-Real-IP $remote_addr;
        proxy_set_header   X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header   X-Forwarded-Proto $scheme;
    }
}
```

> Reemplazar `tudominio.com` por el dominio real.

Habilitar el sitio y verificar la configuración:

```bash
sudo ln -s /etc/nginx/sites-available/taskai /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

### 5. Apuntar el dominio a la VPS

En el panel de DNS del registrar, crear dos registros de tipo **A**:

| Nombre | Tipo | Valor |
|---|---|---|
| `@` | A | `<IP pública de la VPS>` |
| `www` | A | `<IP pública de la VPS>` |

Esperar la propagación del DNS (puede tardar hasta 10 minutos con TTL bajo).

### 6. Obtener el certificado SSL con Certbot

```bash
sudo certbot --nginx -d tudominio.com -d www.tudominio.com
```

Certbot modifica automáticamente la configuración de Nginx para redirigir HTTP → HTTPS y agrega el certificado. Al finalizar, la app estará disponible en `https://tudominio.com`.

Verificar la renovación automática del certificado:

```bash
sudo certbot renew --dry-run
```

La renovación automática ya queda configurada como timer de systemd; no es necesario agregar ningún cron manualmente.

### 7. Verificar el despliegue

```bash
# Estado de todos los servicios
sudo systemctl status taskai nginx

# Logs de la aplicación en tiempo real
sudo journalctl -u taskai -f

# Logs de Nginx
sudo tail -f /var/log/nginx/access.log
sudo tail -f /var/log/nginx/error.log
```

Abrir `https://tudominio.com` en el navegador para confirmar que todo funciona.

---

### Referencia rápida de comandos

| Acción | Comando |
|---|---|
| Reiniciar la app | `sudo systemctl restart taskai` |
| Ver logs en vivo | `sudo journalctl -u taskai -f` |
| Recargar Nginx | `sudo systemctl reload nginx` |
| Renovar SSL manualmente | `sudo certbot renew` |
| Actualizar el código | `cd /opt/taskai && git pull && sudo systemctl restart taskai` |
