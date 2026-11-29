"""Clasificador visual ResNet50 de Navi."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

from core.catalog import Catalog


def redimensionar_con_padding(imagen_bgr: np.ndarray, target_size: int = 224) -> np.ndarray:
    alto, ancho = imagen_bgr.shape[:2]
    escala = min(target_size / alto, target_size / ancho)
    nuevo_alto = int(round(alto * escala))
    nuevo_ancho = int(round(ancho * escala))
    interpolacion = cv2.INTER_AREA if escala < 1.0 else cv2.INTER_CUBIC
    redimensionada = cv2.resize(
        imagen_bgr, (nuevo_ancho, nuevo_alto), interpolation=interpolacion
    )
    pad_arriba = (target_size - nuevo_alto) // 2
    pad_abajo = target_size - nuevo_alto - pad_arriba
    pad_izq = (target_size - nuevo_ancho) // 2
    pad_der = target_size - nuevo_ancho - pad_izq
    return cv2.copyMakeBorder(
        redimensionada,
        pad_arriba,
        pad_abajo,
        pad_izq,
        pad_der,
        borderType=cv2.BORDER_CONSTANT,
        value=(0, 0, 0),
    )


class VisionClassifier:
    """Carga el modelo visual y su orden de clases."""

    def __init__(
        self,
        model_path: str | Path,
        class_names_path: str | Path,
        catalog: Catalog,
        threshold: float = 0.55,
    ):
        self.model_path = Path(model_path)
        self.class_names = json.loads(Path(class_names_path).read_text(encoding="utf-8"))
        self.catalog = catalog
        self.threshold = float(threshold)
        import tensorflow as tf
        from tensorflow.keras.applications.resnet50 import preprocess_input

        self._preprocess_input = preprocess_input
        self.model = tf.keras.models.load_model(self.model_path, compile=False)

    def preprocess_image(self, image_bytes: bytes) -> np.ndarray:
        array = np.frombuffer(image_bytes, dtype=np.uint8)
        image_bgr = cv2.imdecode(array, cv2.IMREAD_COLOR)
        if image_bgr is None:
            raise ValueError("La imagen no se pudo decodificar.")
        image_pad = redimensionar_con_padding(image_bgr, 224)
        image_rgb = cv2.cvtColor(image_pad, cv2.COLOR_BGR2RGB).astype("float32")
        return np.expand_dims(self._preprocess_input(image_rgb), axis=0)

    def predict(self, image_bytes: bytes) -> dict:
        batch = self.preprocess_image(image_bytes)
        probabilities = self.model.predict(batch, verbose=0)[0]
        index = int(np.argmax(probabilities))
        confidence = float(probabilities[index])
        class_name = self.class_names[index]
        product = self.catalog.producto_por_clase(class_name)
        return {
            "clase_visual": class_name,
            "producto": product if confidence >= self.threshold else None,
            "confianza": confidence,
            "supera_umbral": confidence >= self.threshold,
        }
