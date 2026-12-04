# Navi - Asistente multimodal para tienda de videojuegos

Navi es una aplicación web que combina un clasificador textual, un clasificador visual y un agente coordinador para responder consultas de una tienda de videojuegos. Interpreta texto e imágenes, conserva el contexto, valida productos contra el catálogo y deja una traza de cada decisión.

- **App publicada:** https://navi-multimodal-agent.streamlit.app/
- **Repositorio:** https://github.com/sebasmtzm/Navi-Multimodal-Agent
- **Lanzador de Colab:** https://colab.research.google.com/github/sebasmtzm/Navi-Multimodal-Agent/blob/main/notebooks/lanzar_colab.ipynb
- **Video de demostración:** https://drive.google.com/file/d/1Ce4AnXrgoidbGkcbjKe5wAtWN59oVWXJ/view?usp=drive_link

## Cómo funciona

El agente recibe texto, imagen o ambos. Primero percibe la entrada, después clasifica la intención y el producto visual, consulta la memoria, valida el producto contra el catálogo, aplica la guardia de dominio y construye la respuesta. Cada turno guarda una traza y actualiza la memoria de la sesión.

La app funciona de dos maneras:

- Si `API_URL` está configurada y responde, usa la API REST con Flask.
- Si `API_URL` no existe o la API no responde, ejecuta el agente local y registra `fallback_local` en la traza.

La memoria se conserva en `st.session_state` y el agente local se carga una sola vez con `st.cache_resource`.

## Estructura

```text
app.py                         Interfaz Streamlit
api.py                         API REST Flask
agent.py                       Agente, memoria y trazabilidad
core/artifact_loader.py        Descarga y validación de artefactos
core/nlp.py                    Clasificador de intenciones
core/vision.py                 Clasificador visual ResNet50
core/catalog.py                Catálogo y reglas de dominio
tests/                         Pruebas funcionales
notebooks/lanzar_colab.ipynb   Lanzador de Colab
notebooks/agente-Navi.ipynb    Notebook informativo
requirements.txt               Dependencias
```

## Requisitos

- Para usar la app publicada, solo necesitas navegador e internet.
- Para el modo API o la demo desde Colab, necesitas una cuenta de Google.
- La primera carga descarga los artefactos automáticamente; no hay que instalar nada a mano.

## Modo 1: uso normal de la app (sin Colab)

Abre la app publicada:

https://navi-multimodal-agent.streamlit.app/

Si Streamlit Cloud muestra que está dormida, espera a que despierte. La primera consulta puede tardar porque descarga los artefactos y carga TensorFlow y ResNet50.

Desde ahí puedes probar texto, imagen, memoria y consultas fuera de dominio. No necesitas abrir Colab ni configurar `API_URL`: si no hay API, la app usa el agente local.

Los artefactos se descargan automáticamente desde el enlace indicado en la sección **Artefactos**. La app los extrae en una carpeta temporal y valida los archivos necesarios.

## Modo 2: API REST desde Colab

La API REST se levanta desde el lanzador de Colab. El notebook clona el repositorio, descarga los artefactos, inicia Flask y genera un túnel de Cloudflare para exponer la API.

1. Abre el lanzador:

   https://colab.research.google.com/github/sebasmtzm/Navi-Multimodal-Agent/blob/main/notebooks/lanzar_colab.ipynb

2. Ejecuta las celdas de las secciones 1 a 4: instalación, artefactos, API y túnel.
3. En la sección **4.1 URL**, copia la URL generada:

   ```text
   https://algo.trycloudflare.com
   ```

4. Usa esa URL como `API_URL`.

   En local:

   ```powershell
   # Windows PowerShell
   $env:API_URL = "https://algo.trycloudflare.com"
   streamlit run app.py
   ```

   En Streamlit Cloud, si tienes acceso a la configuración de la app:

   - Entra a **Settings → Secrets**.
   - Agrega:

     ```toml
     API_URL = "https://algo.trycloudflare.com"
     ```

   - Guarda y reinicia la app con **Reboot app**.

5. Verifica que la API responda:

   ```text
   https://algo.trycloudflare.com/health
   ```

6. En la app, pulsa **Verificar API**. Si responde, se muestra el modo API REST. Si no responde, la app continúa con el agente local.

La URL debe ser la base, sin `/agent` al final. El túnel de Colab es temporal: si se detiene, genera una nueva URL y actualiza `API_URL`.

## Modo 3: demo completa desde Colab

Si quieres mostrar la app sin abrir Streamlit Cloud, usa el mismo lanzador y descomenta la sección 5.

1. Ejecuta las celdas de las secciones 1 a 4, como en el modo API REST.
2. Descomenta las celdas de la **sección 5** del notebook.
3. Ejecútalas: se levanta Streamlit y se genera un segundo túnel.
4. Abre el enlace que imprime la última celda.

La sección 5 viene comentada para no abrir dos interfaces a la vez. El enlace es temporal y cambia si se reinicia el túnel.

## Artefactos

La app descarga el ZIP desde:

https://drive.google.com/uc?id=1I9pTmFCsJwd-ZgQiSRmMg9sptGtmxua2

El ZIP contiene el modelo visual, el clasificador textual, el catálogo y la configuración.

La descarga se hace con `gdown`. Si el enlace cambia, actualízalo en `core/artifact_loader.py` o define `NAVI_ARTIFACT_URL`.

En modo API, la app no descarga artefactos; la API es la que carga el agente y los modelos.

## Endpoints

- `GET /`: información del servicio.
- `GET /health`: estado del servicio y de los modelos.
- `GET /metrics`: solicitudes, errores y latencias p50/p95.
- `POST /chat`: inferencia de intención a partir de texto.
- `POST /predict-image`: clasificación de una imagen JPG o PNG.
- `POST /agent`: entrada multimodal; acepta JSON o `multipart`.

## Pruebas

Las pruebas principales se hicieron desde la app: consultas de texto, imágenes, memoria, fuera de dominio, interfaz y despliegue. En `tests/` están las pruebas de catálogo y agente. El modo API se probó con el lanzador de Colab activo y el túnel generado.

## Problemas comunes

**La app tarda en abrir o aparece dormida.**  
Streamlit Community Cloud suspende apps inactivas. Abre la URL y espera a que despierte.

**La primera consulta tarda alrededor de 13 segundos.**  
Es el cold start: descarga de artefactos y carga de TensorFlow/ResNet50.

**La app no usa la API aunque configuré `API_URL`.**  
Verifica `/health`, revisa que el secreto esté guardado y reinicia la app. La URL debe ser la base, sin `/agent`.

**El túnel de Colab dejó de funcionar.**  
La URL de `trycloudflare.com` es temporal. Genera una nueva y actualiza `API_URL`.

**Error 413 al subir una imagen.**  
La imagen supera el límite de 5 MB.

## Ética y límites

- Navi es un prototipo educativo; la confianza del modelo no equivale a certeza.
- El usuario debe verificar precio y existencia con el personal de la tienda.
- No se deben cargar imágenes con datos personales, rostros, documentos o menores.
- El conjunto de prueba es pequeño; los resultados son evidencia inicial.
- La clase fuera de dominio tiene el F1 más bajo y depende de reglas explícitas.
- No debe usarse para decisiones automáticas de compra, crédito o atención médica.

## Estado de entrega

Versión final de Navi:

- App pública en Streamlit Cloud.
- Agente multimodal con texto, imagen, memoria, catálogo y traza.
- API REST opcional con Flask.
- Fallback local para conservar la URL pública.
- Artefactos descargados desde el enlace del proyecto.
- Pruebas funcionales y documentación del proyecto.

El documento, las capturas y el video de demostración se entregan por separado.
