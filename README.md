# Asistente virtual para tienda de videojuegos (Navi)

Avance 2 del Proyecto — Desarrollo de aplicaciones con IA  
Sebastian Martinez Maldonado — 7302634

Navi conserva la base del Avance 1 y añade un clasificador de intenciones entrenado y un clasificador visual de productos. El sistema procesa texto e imagen, identifica la intención y el producto, consulta el catálogo y genera una respuesta.

## Contenido

- `chatbot_navi.ipynb`: con los módulos 0 a 17.

## Requisitos

- Google Colab o un entorno con Python 3.10 o superior.
- TensorFlow/Keras, scikit-learn, NLTK, OpenCV, NumPy, pandas, matplotlib, seaborn y gdown.
- Acceso al archivo `dataset_navi_full.zip` alojado en Google Drive.

## Cómo ejecutarlo

1. Abrir `chatbot_navi.ipynb` en Google Colab.
2. Ejecutar las celdas en orden.
3. El módulo 1 descarga y descomprime el dataset visual directamente desde Google Drive con `gdown`; no es necesario descargarlo manualmente.
4. Al final, el módulo 17 permite probar el chat en vivo. Para una imagen, escribir el nombre de una clase (`dualsense`, `nintendo_switch`, `playstation_5`, `teclado_gamer` o `xbox_one`) o una ruta válida.

## Resultados de referencia

- Texto: **80.85 %** de accuracy y **82.24 %** de F1 con BoW + SVM; validación cruzada de **0.727 ± 0.042**.
- Imagen: **93.10 %** de accuracy en 29 imágenes de prueba.
- Integración: **14/15** casos funcionales.
- El caso de gift cards se documenta como una limitación de contexto/producto, no como un acierto.

## Enlaces

- Repositorio: https://github.com/sebasmtzm/Chatbot-Navi
- Notebook: `chatbot_navi.ipynb`