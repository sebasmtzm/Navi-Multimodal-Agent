# Arquitectura de Navi

```text
Usuario
  |
  v
app.py (Streamlit)
  |  HTTP JSON / multipart
  v
api.py (Flask, stateless)
  |
  v
agent.py (agente hibrido)
  |-- core/nlp.py       -> intencion y confianza
  |-- core/vision.py    -> producto y confianza
  `-- core/catalog.py   -> precio, stock y validacion
  |
  v
artefactos (Drive o carpeta local)
```

## Flujo

1. El usuario escribe, sube una imagen o hace ambas cosas.
2. Streamlit envia texto, imagen y memoria de sesion a la API.
3. Flask valida el contenido y llama al agente.
4. El agente clasifica el texto, clasifica la imagen si existe y valida el producto contra el catalogo.
5. El agente construye la respuesta y devuelve una traza.
6. Streamlit muestra respuesta, confianza y traza; guarda la memoria en `st.session_state`.
7. La API registra la solicitud en `/metrics` y en `api.log`.

## Separacion de responsabilidades

- La interfaz no carga modelos.
- La API no contiene reglas de negocio.
- El agente decide y coordina.
- `core/` ejecuta NLP, vision y catalogo.
- Los artefactos son datos; no se versionan si son pesados.

## Memoria

La API es stateless. La memoria se conserva en Streamlit y viaja en cada solicitud. El agente devuelve la memoria actualizada.

## Errores

- 400: entrada invalida.
- 413: archivo mayor a 5 MB.
- 500: error interno sin detalles tecnicos.
- Si la API no responde, Streamlit muestra un mensaje y no rompe la sesion.
