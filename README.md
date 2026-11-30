# Navi - Agente multimodal para tienda de videojuegos

Navi integra un chatbot de intenciones, un clasificador visual ResNet50 y un agente hibrido que coordina ambos componentes para resolver consultas de una tienda de videojuegos.

## Arquitectura

Modo de entrega, sin API externa:

```text
Streamlit (app.py)
  -> Agente (agent.py)
      -> NLP (core/nlp.py)
      -> Vision (core/vision.py)
      -> Catalogo (core/catalog.py)
  -> Artefactos (descarga publica o carpeta local)
```

El agente se carga una sola vez con `st.cache_resource`. La memoria conversacional se conserva en la sesion de Streamlit.

Modo alternativo local:

```text
Streamlit (app.py) -> API Flask (api.py) -> Agente
```

## Archivos

- `app.py`: interfaz Streamlit; modo de entrega sin API.
- `api.py`: API REST Flask opcional para pruebas locales.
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

El modelo visual no se sube a GitHub. El ZIP publico se descarga al iniciar la app.

## Ejecucion local

Modo de entrega, sin API:

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

La app descarga los artefactos publicos la primera vez. Si ya tienes la carpeta local, define:

```bash
set NAVI_ARTIFACTS_DIR=C:\ruta\a\navi_artefactos
streamlit run app.py
```

La API Flask queda como modo alternativo para pruebas de endpoints:

```bash
python api.py
```

La app de Streamlit de entrega ya no depende de esa API ni de un tunel.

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
- Agente: se ejecuta dentro de Streamlit; no requiere API ni tunel para la entrega.
- Artefactos: Google Drive publico; se descargan al iniciar.
- Secretos: no se requiere `API_URL` para la app de entrega.
- Flask: opcional para pruebas locales y evidencia de la arquitectura.
- Tunel Cloudflare: solo para demos temporales, nunca para la URL publica final.

## Consideraciones

- La confianza del modelo no es una certeza.
- El agente valida el producto contra el catalogo.
- Las consultas fuera de dominio se derivan al equipo de tienda.
- No se deben subir imagenes con datos personales.
- La memoria del cuaderno es una simulacion; en la app se conserva en la sesion de Streamlit.

## Estado

Version de entrega: app autocontenida en Streamlit, sin dependencia de Flask para la URL publica. Pendiente: despliegue final, capturas, reporte y video.
