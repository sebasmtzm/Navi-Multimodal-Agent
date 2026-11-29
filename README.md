# Navi - Agente multimodal para tienda de videojuegos

Navi integra un chatbot de intenciones, un clasificador visual ResNet50 y un agente hibrido que coordina ambos componentes para resolver consultas de una tienda de videojuegos.

## Arquitectura

```text
Streamlit (app.py)
  -> API Flask (api.py)
      -> Agente (agent.py)
          -> NLP (core/nlp.py)
          -> Vision (core/vision.py)
          -> Catalogo (core/catalog.py)
      -> Artefactos (Drive o carpeta local)
```

La interfaz no carga modelos. La API es stateless y el agente recibe el historial desde Streamlit.

## Archivos

- `app.py`: interfaz Streamlit.
- `api.py`: API REST Flask.
- `agent.py`: agente hibrido y memoria.
- `core/nlp.py`: preprocesamiento y clasificador de intenciones.
- `core/vision.py`: clasificador visual ResNet50.
- `core/catalog.py`: catalogo, productos y reglas de dominio.
- `tests/`: pruebas funcionales.
- `notebooks/lanzar_colab.ipynb`: notebook lanzador para Colab.

## Artefactos necesarios

La API busca por defecto:

```text
artifacts/
  clasificador_intenciones.joblib
  vectorizador_tfidf.joblib
  navi_resnet50.keras
  catalogo.json
  clases_visuales.json
  config.json
  intenciones.json
```

Tambien se puede indicar otra ruta:

```bash
export NAVI_ARTIFACTS_DIR="/content/navi_artefactos"
```

En Colab los artefactos se descargan desde Google Drive. El modelo visual no se sube a GitHub.

## Ejecucion local

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
pip install -r requirements.txt
python api.py
```

En otra terminal:

```bash
streamlit run app.py
```

La app busca la API en `http://localhost:5000`. Para cambiarla:

```bash
set API_URL=http://127.0.0.1:5000
streamlit run app.py
```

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
- API: Flask en Colab/PC con Cloudflare Tunnel, o en Render/Railway para una URL estable.
- Artefactos: Google Drive; se descargan al iniciar.
- Secretos: `API_URL` en Streamlit secrets; nunca en GitHub.

## Consideraciones

- La confianza del modelo no es una certeza.
- El agente valida el producto contra el catalogo.
- Las consultas fuera de dominio se derivan al equipo de tienda.
- No se deben subir imagenes con datos personales.
- La memoria del cuaderno es una simulacion; en la app se conserva en la sesion de Streamlit.

## Estado

Version inicial del Proyecto Final. Pendiente: pruebas con artefactos, despliegue y capturas.
