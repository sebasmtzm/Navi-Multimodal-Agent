# Navi - Agente multimodal para tienda de videojuegos

Navi integra un chatbot de intenciones, un clasificador visual ResNet50 y un agente hibrido que coordina ambos componentes para resolver consultas de una tienda de videojuegos.

## Arquitectura

La app intenta usar la API REST cuando `API_URL` está configurada y responde; si no, usa el agente local. Esto mantiene una URL pública estable y permite demostrar la integración con Flask.

```text
Streamlit (app.py)
  -> API Flask (api.py) -> Agente (agent.py)
  -> o Agente local (agent.py)
      -> NLP (core/nlp.py)
      -> Vision (core/vision.py)
      -> Catalogo (core/catalog.py)
  -> Artefactos (solo cuando se usa el modo local)
```

El agente local se carga una sola vez con `st.cache_resource`. La memoria conversacional se conserva en la sesion de Streamlit. Si la API responde, la app no descarga ni carga los artefactos locales.

## Archivos

- `app.py`: interfaz Streamlit; modo API con fallback local.
- `api.py`: API REST Flask para inferencia y pruebas.
- `agent.py`: agente hibrido y memoria.
- `core/artifact_loader.py`: descarga y localiza los artefactos publicos.
- `core/nlp.py`: preprocesamiento y clasificador de intenciones.
- `core/vision.py`: clasificador visual ResNet50.
- `core/catalog.py`: catalogo, productos y reglas de dominio.
- `tests/`: pruebas funcionales.
- `notebooks/lanzar_colab.ipynb`: notebook lanzador para Colab.
- `notebooks/agente-Navi.ipynb`: version informativa de V8.

## Artefactos necesarios

La app busca los artefactos en este orden:

1. La ruta indicada en `NAVI_ARTIFACTS_DIR`.
2. `/tmp/navi_artefactos` o la carpeta temporal del sistema.
3. Descarga automatica del ZIP publico si no existen.

Archivos requeridos:

```text
navi_artefactos/
  clasificador_intenciones.joblib
  vectorizador_tfidf.joblib
  navi_resnet50.keras
  catalogo.json
  clases_visuales.json
  config.json
  intenciones.json
```

Para usar una copia local:

```bash
export NAVI_ARTIFACTS_DIR="/content/navi_artefactos"
```

El modelo visual no se sube a GitHub. El ZIP público se descarga solo cuando la app usa el agente local; si `API_URL` responde, la descarga no se realiza.

## Ejecucion local

Modo local (fallback):

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

En modo local, la app descarga los artefactos públicos la primera vez. Si ya tienes la carpeta local, define:

```bash
set NAVI_ARTIFACTS_DIR=C:\ruta\a\navi_artefactos
streamlit run app.py
```

Para usar la API REST, inicia Flask:

```bash
python api.py
```

En otra terminal, configura `API_URL` antes de abrir Streamlit:

```bash
set API_URL=http://127.0.0.1:5000
streamlit run app.py
```

Si `API_URL` no está definida o la API no responde, la app usa el agente local y descarga los artefactos. La URL pública no depende del túnel.

## Endpoints

- `GET /`: informacion del servicio.
- `GET /health`: estado de la API y modelos.
- `GET /metrics`: solicitudes, errores y latencia p50/p95.
- `POST /chat`: texto.
- `POST /predict-image`: imagen en el campo `file` o `imagen`.
- `POST /agent`: texto e imagen; acepta multipart o JSON con `imagen_base64`.

Ejemplo de respuesta:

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

Las pruebas de API requieren que los artefactos esten disponibles. Las pruebas de catalogo y agente usan datos controlados.

## Despliegue

- Frontend: Streamlit Community Cloud conectado al repositorio.
- Agente: usa la API REST si `API_URL` responde; si no, ejecuta el agente local.
- Artefactos: Google Drive publico; se descargan solo en modo local.
- Secretos: `API_URL` es opcional; se configura solo para la demo con Flask.
- Flask: API REST para inferencia y evidencia de la arquitectura.
- Tunel Cloudflare: solo para demos temporales; no es necesario para la URL publica final.

## Consideraciones

- La confianza del modelo no es una certeza.
- El agente valida el producto contra el catalogo.
- Las consultas fuera de dominio se derivan al equipo de tienda.
- No se deben subir imagenes con datos personales.
- La memoria del cuaderno es una simulacion; en la app se conserva en la sesion de Streamlit.

## Estado

Version de entrega: app autocontenida en Streamlit, sin dependencia de Flask para la URL publica. Pendiente: despliegue final, capturas, reporte y video.
