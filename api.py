"""API REST de Navi: texto, imagen y agente multimodal."""

from __future__ import annotations

import base64
import json
import logging
import os
import threading
import time
from io import BytesIO
from pathlib import Path

from flask import Flask, g, jsonify, request
from PIL import Image
from werkzeug.utils import secure_filename

from agent import AgentNavi
from core.catalog import Catalog
from core.nlp import NLPClassifier
from core.vision import VisionClassifier

logging.basicConfig(
    filename="api.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}


class Metrics:
    def __init__(self):
        self.lock = threading.Lock()
        self.requests = 0
        self.errors = 0
        self.latencies: list[float] = []

    def record(self, latency: float, status: int):
        with self.lock:
            self.requests += 1
            self.latencies.append(float(latency))
            if status >= 400:
                self.errors += 1

    def snapshot(self) -> dict:
        with self.lock:
            latencies = sorted(self.latencies)
            count = len(latencies)
            p50 = latencies[int(0.50 * (count - 1))] if count else None
            p95 = latencies[int(0.95 * (count - 1))] if count else None
            return {
                "solicitudes": self.requests,
                "errores": self.errors,
                "tasa_error": round(self.errors / max(self.requests, 1), 3),
                "latencia_p50_ms": round(p50 * 1000, 1) if p50 is not None else None,
                "latencia_p95_ms": round(p95 * 1000, 1) if p95 is not None else None,
            }


METRICS = Metrics()


class Services:
    def __init__(self, artifacts_dir: str | Path):
        self.artifacts_dir = Path(artifacts_dir)
        config = json.loads((self.artifacts_dir / "config.json").read_text(encoding="utf-8"))
        self.catalog = Catalog(self.artifacts_dir / "catalogo.json")
        self.nlp = NLPClassifier(
            self.artifacts_dir / "clasificador_intenciones.joblib",
            threshold=config.get("umbral_nlp", 0.28),
        )
        self.vision = VisionClassifier(
            self.artifacts_dir / "navi_resnet50.keras",
            self.artifacts_dir / "clases_visuales.json",
            self.catalog,
            threshold=config.get("umbral_visual", 0.55),
        )
        intents_path = self.artifacts_dir / "intenciones.json"
        self.intents = (
            json.loads(intents_path.read_text(encoding="utf-8"))
            if intents_path.exists()
            else {}
        )
        self.agent = AgentNavi(
            self.nlp,
            self.vision,
            self.catalog,
            umbral_nlp=config.get("umbral_nlp", 0.28),
            umbral_visual=config.get("umbral_visual", 0.55),
            respuestas_fallback=config.get("respuestas_fallback"),
            intenciones=self.intents,
        )


def artifact_dir() -> Path:
    return Path(
        os.getenv(
            "NAVI_ARTIFACTS_DIR",
            "/content/navi_artefactos" if Path("/content").exists() else "artifacts",
        )
    )


SERVICES = Services(artifact_dir())


def extension_valida(nombre: str) -> bool:
    return "." in nombre and nombre.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def leer_memoria(valor) -> dict:
    if not valor:
        return {}
    if isinstance(valor, dict):
        return valor
    return json.loads(valor)


def validar_imagen(image_bytes: bytes):
    if not image_bytes:
        raise ValueError("La imagen esta vacia.")
    try:
        Image.open(BytesIO(image_bytes)).verify()
    except Exception as exc:
        raise ValueError("El archivo no es una imagen valida.") from exc


def procesar_entrada():
    if request.mimetype == "multipart/form-data":
        mensaje = request.form.get("mensaje", "").strip()
        memoria = leer_memoria(request.form.get("memoria", "{}"))
        archivo = request.files.get("imagen") or request.files.get("file")
        image_bytes = archivo.read() if archivo else None
        if archivo:
            nombre = secure_filename(archivo.filename or "")
            if not extension_valida(nombre):
                raise ValueError("Formato no permitido. Usa JPG, JPEG o PNG.")
            validar_imagen(image_bytes)
        return mensaje, image_bytes, memoria

    data = request.get_json(silent=True) or {}
    mensaje = str(data.get("mensaje", "")).strip()
    memoria = leer_memoria(data.get("memoria", {}))
    image_bytes = None
    if data.get("imagen_base64"):
        try:
            image_bytes = base64.b64decode(data["imagen_base64"], validate=True)
        except Exception as exc:
            raise ValueError("imagen_base64 no es valido.") from exc
        validar_imagen(image_bytes)
    return mensaje, image_bytes, memoria


@app.before_request
def iniciar_tiempo():
    g.inicio = time.perf_counter()


@app.after_request
def registrar_tiempo(response):
    if hasattr(g, "inicio"):
        METRICS.record(time.perf_counter() - g.inicio, response.status_code)
    return response


@app.get("/")
def inicio():
    return jsonify(
        {
            "servicio": "Navi Multimodal Agent",
            "endpoints": ["/health", "/metrics", "/chat", "/predict-image", "/agent"],
        }
    )


@app.get("/favicon.ico")
def favicon():
    return "", 204


@app.get("/health")
def health():
    return jsonify(
        {
            "estado": "ok",
            "artefactos": str(SERVICES.artifacts_dir),
            "modelo_texto": SERVICES.nlp.model_path.name,
            "modelo_visual": SERVICES.vision.model_path.name,
        }
    )


@app.get("/metrics")
def metrics():
    return jsonify(METRICS.snapshot())


@app.post("/chat")
def chat():
    mensaje, _, memoria = procesar_entrada()
    if not mensaje:
        return jsonify({"error": "Envia el campo mensaje."}), 400
    resultado = SERVICES.agent.responder(mensaje=mensaje, memoria=memoria)
    return jsonify(resultado)


@app.post("/predict-image")
def predict_image():
    mensaje, image_bytes, memoria = procesar_entrada()
    if not image_bytes:
        return jsonify({"error": "Envia una imagen en el campo file."}), 400
    resultado = SERVICES.agent.responder(
        mensaje=mensaje, image_bytes=image_bytes, memoria=memoria
    )
    return jsonify(resultado)


@app.post("/agent")
def agent_endpoint():
    mensaje, image_bytes, memoria = procesar_entrada()
    if not mensaje and not image_bytes:
        return jsonify({"error": "Envia texto o imagen."}), 400
    resultado = SERVICES.agent.responder(
        mensaje=mensaje, image_bytes=image_bytes, memoria=memoria
    )
    return jsonify(resultado)


@app.errorhandler(413)
def demasiado_grande(_):
    return jsonify({"error": "El archivo supera el limite de 5 MB."}), 413


@app.errorhandler(ValueError)
def valor_invalido(error):
    return jsonify({"error": str(error) or "Solicitud invalida."}), 400


@app.errorhandler(400)
def solicitud_invalida(error):
    return jsonify({"error": str(error) or "Solicitud invalida."}), 400


@app.errorhandler(500)
def error_interno(error):
    logging.exception("Error interno: %s", error)
    return jsonify({"error": "Error interno del servidor."}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), threaded=True)
