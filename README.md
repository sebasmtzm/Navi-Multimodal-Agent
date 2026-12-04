# Navi - Asistente multimodal para tienda de videojuegos

Navi es una aplicación web que combina un clasificador textual, un clasificador visual y un agente coordinador para responder consultas de una tienda de videojuegos. Interpreta texto e imágenes, conserva el contexto de la conversación, valida productos contra el catálogo y deja una traza de cada decisión.

- **App publicada:** https://navi-multimodal-agent.streamlit.app/
- **Repositorio:** https://github.com/sebasmtzm/Navi-Multimodal-Agent
- **Lanzador de Colab:** https://colab.research.google.com/github/sebasmtzm/Navi-Multimodal-Agent/blob/main/notebooks/lanzar_colab.ipynb

## Qué resuelve

Navi atiende consultas de precio, existencias, horario, soporte técnico e identificación de productos por imagen. También reconoce consultas fuera de dominio y las deriva al personal de la tienda en lugar de inventar una respuesta.

El flujo del agente es:

1. Percibe texto, imagen o ambos.
2. Clasifica la intención y, si hay imagen, el producto visual.
3. Consulta la memoria de producto e intención.
4. Valida el producto contra el catálogo.
5. Aplica la guardia de dominio.
6. Construye la respuesta y guarda la traza del turno.

## Arquitectura

La aplicación funciona en dos modos:

```text
Streamlit (app.py)
  -> API REST Flask (api.py) -> Agente (agent.py)
  -> o Agente local (agent.py)
      -> NLP (core/nlp.py)
      -> Visión (core/vision.py)
      -> Catálogo (core/catalog.py)
  -> Artefactos (solo en modo local)
```

- Si `API_URL` está configurada y responde, la app usa `POST /agent` y no descarga artefactos locales.
- Si `API_URL` no existe o la API no responde, la app ejecuta `AgentNavi` local, descarga los artefactos y agrega `fallback_local` a la traza.
- La memoria conversacional se conserva en `st.session_state`.
- El agente local se carga una sola vez con `st.cache_resource`.
- El tiempo de espera de la API es `(2, 90)` segundos.

Esta arquitectura mantiene una URL pública estable en Streamlit Cloud aunque el túnel o la API no estén disponibles.

## Estructura del repositorio

```text
app.py                         Interfaz Streamlit y selección API/fallback
api.py                         API REST Flask
agent.py                       Agente, memoria, validación y trazabilidad
core/artifact_loader.py        Descarga y validación de artefactos
core/nlp.py                    Preprocesamiento y clasificador de intenciones
core/vision.py                 Clasificador visual ResNet50
core/catalog.py                Catálogo, productos y reglas de dominio
tests/                         Pruebas funcionales
notebooks/lanzar_colab.ipynb   Lanzador de Colab con túnel y API
notebooks/agente-Navi.ipynb    Notebook informativo del agente
requirements.txt               Dependencias
.streamlit/config.toml         Configuración de Streamlit
```

## Requisitos

- Python 3.11 recomendado.
- `pip` actualizado.
- Conexión a internet para la primera descarga de artefactos.
- El ZIP de artefactos debe ser público.
- TensorFlow se instala desde `requirements.txt`; la primera carga puede tardar.

## Guía rápida de uso

### 1. Abrir la app publicada

Abre:

https://navi-multimodal-agent.streamlit.app/

Si Streamlit Cloud muestra que la app está dormida, espera a que despierte. La primera consulta puede tardar más porque descarga los artefactos y carga TensorFlow y ResNet50.

En la barra lateral se muestra el modo de ejecución. Si `API_URL` está configurada, aparece la opción **Verificar API**.

### 2. Ejecutar Navi en local

Clona el repositorio y crea un entorno virtual:

```bash
git clone https://github.com/sebasmtzm/Navi-Multimodal-Agent.git
cd Navi-Multimodal-Agent
python -m venv .venv
```

Activa el entorno:

```powershell
# Windows PowerShell
.venv\Scripts\Activate.ps1
```

```bat
:: Windows CMD
.venv\Scripts\activate.bat
```

```bash
# Linux / macOS
source .venv/bin/activate
```

Instala las dependencias:

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

Ejecuta la app:

```bash
streamlit run app.py
```

En el primer arranque, `core/artifact_loader.py` descarga el ZIP público, lo extrae en una carpeta temporal y valida estos archivos:

```text
navi_resnet50.keras
clasificador_intenciones.joblib
vectorizador_tfidf.joblib
catalogo.json
clases_visuales.json
config.json
intenciones.json
```

Si ya tienes una copia local de los artefactos:

```powershell
# Windows PowerShell
$env:NAVI_ARTIFACTS_DIR = "C:\ruta\a\navi_artefactos"
streamlit run app.py
```

```bash
# Linux / macOS
export NAVI_ARTIFACTS_DIR="/ruta/a/navi_artefactos"
streamlit run app.py
```

La app busca los artefactos en este orden:

1. `NAVI_ARTIFACTS_DIR`.
2. La carpeta temporal del sistema.
3. El ZIP público configurado en `core/artifact_loader.py`.

### 3. Usar la API REST en local

La API REST es opcional. Sirve para demostrar la integración entre Streamlit y Flask.

En una terminal, inicia Flask:

```bash
python api.py
```

La API queda disponible en `http://127.0.0.1:5000`.

En otra terminal, configura `API_URL` y abre Streamlit:

```powershell
# Windows PowerShell
$env:API_URL = "http://127.0.0.1:5000"
streamlit run app.py
```

```bat
:: Windows CMD
set API_URL=http://127.0.0.1:5000
streamlit run app.py
```

```bash
# Linux / macOS
export API_URL="http://127.0.0.1:5000"
streamlit run app.py
```

Verifica la API desde el navegador o con:

```bash
curl http://127.0.0.1:5000/health
```

En la app, usa **Verificar API** en la barra lateral. Si la API responde, la app muestra el modo API REST. Si no responde, continúa con el agente local y registra `fallback_local` en la traza.

### 4. Activar Flask en la app publicada

Esto solo es posible si tienes acceso a la configuración de la app en Streamlit Community Cloud. Si no tienes acceso a **Secrets**, la app seguirá funcionando en modo local y no podrás activar la API desde la interfaz.

#### Paso 1: publicar Flask en una URL accesible

Tienes dos opciones.

**Opción A: backend persistente (recomendado para una entrega estable)**

Despliega `api.py` en un servicio que ejecute un proceso Python, por ejemplo Render, Railway, Fly.io o una máquina virtual. Usa `gunicorn`:

```bash
gunicorn api:app --bind 0.0.0.0:$PORT
```

El servicio debe exponer `GET /health`. Guarda la URL pública, por ejemplo:

```text
https://navi-api.onrender.com
```

**Opción B: Colab + Cloudflare Tunnel (solo demostración temporal)**

Abre el lanzador:

https://colab.research.google.com/github/sebasmtzm/Navi-Multimodal-Agent/blob/main/notebooks/lanzar_colab.ipynb

Ejecuta las celdas y copia la URL que termina en `.trycloudflare.com`. Esa URL cambia cada vez que se reinicia el túnel y deja de funcionar cuando se detiene Colab. No la guardes en el repositorio.

#### Paso 2: comprobar la API

Antes de tocar Streamlit, verifica:

```bash
curl https://tu-url-flask/health
```

Debe responder con estado 200 y un JSON del servicio.

#### Paso 3: configurar el secreto en Streamlit Cloud

1. Entra a https://share.streamlit.io/.
2. Abre la app **navi-multimodal-agent**.
3. Entra a **Settings** o **Manage app**.
4. Abre **Secrets**.
5. Agrega:

```toml
API_URL = "https://tu-url-flask"
```

No agregues `/agent` al final. La app construye `POST {API_URL}/agent` y `GET {API_URL}/health`.

6. Guarda los cambios.
7. Reinicia la app con **Reboot app** o **Redeploy**.

#### Paso 4: verificar en la app

1. Abre la URL pública.
2. Revisa que la barra lateral diga **API REST configurada**.
3. Pulsa **Verificar API**.
4. Envía una consulta de texto y una consulta con imagen.
5. Confirma que la traza no contiene `fallback_local`.

Si aparece `fallback_local`, la API no está respondiendo. Revisa la URL, el endpoint `/health`, la vigencia del túnel y los logs de Streamlit.

#### Paso 5: volver al modo local

Elimina o comenta el secreto `API_URL` y reinicia la app. La app volverá al agente local y descargará los artefactos si no están en caché.

## Endpoints de la API

- `GET /`: información del servicio.
- `GET /health`: estado del servicio y de los modelos.
- `GET /metrics`: solicitudes, errores y latencias p50/p95.
- `POST /chat`: inferencia de intención a partir de texto.
- `POST /predict-image`: clasificación de una imagen JPG o PNG.
- `POST /agent`: entrada multimodal; acepta JSON o `multipart` y devuelve respuesta, producto, confianza y traza.

Ejemplo de respuesta de `/agent`:

```json
{
  "respuesta": "El precio de Nintendo Switch es $6,999.",
  "intencion": "consultar_precio",
  "producto": "Nintendo Switch",
  "confianza_texto": 0.73,
  "confianza_visual": 0.99,
  "fuente_producto": "visual (99.5%)",
  "trace": [
    {"paso": "percibir", "detalle": "texto e imagen"},
    {"paso": "clasificar_texto", "detalle": "consultar_precio"},
    {"paso": "clasificar_imagen", "detalle": "nintendo_switch"},
    {"paso": "validar_producto", "detalle": "Nintendo Switch"}
  ]
}
```

## Pruebas

```bash
pytest -q
```

Las pruebas de API requieren que los artefactos estén disponibles o que la API esté en ejecución. Las pruebas de catálogo y agente usan datos controlados.

## Despliegue en Streamlit Community Cloud

- Repositorio conectado: `sebasmtzm/Navi-Multimodal-Agent`.
- Archivo principal: `app.py`.
- Python recomendado: 3.11.
- Artefactos: ZIP público de Google Drive; no se suben a GitHub.
- `API_URL`: opcional, se configura en **Secrets**.
- El túnel de Cloudflare es solo para demostraciones temporales.
- La URL pública no depende de Flask para seguir funcionando.

## Problemas comunes

**La app tarda en abrir o muestra que está dormida.**  
Streamlit Community Cloud suspende apps inactivas. Abre la URL y espera a que despierte.

**La primera consulta tarda alrededor de 13 segundos.**  
Es el cold start: descarga de artefactos y carga de TensorFlow/ResNet50. Las consultas siguientes son más rápidas.

**La app no usa la API aunque configuré `API_URL`.**  
Revisa que el secreto esté guardado, que `/health` responda y que hayas reiniciado la app. La URL debe ser la base, sin `/agent`.

**El túnel de Colab dejó de funcionar.**  
La URL de `trycloudflare.com` cambia en cada sesión. Actualiza `API_URL` en Secrets y reinicia la app, o usa un backend persistente.

**Error 413 al subir una imagen.**  
La imagen supera el límite de 5 MB. Reduce su tamaño antes de enviarla.

**No se encuentran los artefactos.**  
Verifica que el ZIP público siga accesible y que `core/artifact_loader.py` pueda descargarlo. También puedes definir `NAVI_ARTIFACTS_DIR` con una copia local.

**TensorFlow no instala correctamente.**  
Usa Python 3.11, actualiza `pip` y vuelve a instalar `requirements.txt` en un entorno virtual limpio.

## Ética y límites

- Navi es un prototipo educativo; la confianza del modelo no equivale a certeza.
- El usuario debe verificar precio y existencia con el personal de la tienda.
- No se deben cargar imágenes con datos personales, rostros, documentos o menores.
- El conjunto de prueba es pequeño; los resultados deben interpretarse como evidencia inicial.
- La clase fuera de dominio tiene el F1 más bajo y depende de reglas de dominio explícitas.
- No debe usarse para decisiones automáticas de compra, crédito o atención médica.

## Estado de entrega

Versión final de Navi:

- App pública en Streamlit Cloud.
- Agente multimodal con texto, imagen, memoria, catálogo y traza.
- API REST opcional con Flask.
- Fallback local para conservar la URL pública.
- Artefactos descargados desde un ZIP público.
- Pruebas funcionales y documentación del proyecto.

El documento, las capturas y el video de demostración se entregan por separado.
