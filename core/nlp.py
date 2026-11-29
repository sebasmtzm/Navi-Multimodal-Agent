"""Clasificador de intenciones y preprocesamiento de texto de Navi."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import joblib
from nltk.stem import SnowballStemmer
from nltk.tokenize import RegexpTokenizer

TOKENIZER = RegexpTokenizer(r"\w+")
STEMMER = SnowballStemmer("spanish")

STOPWORDS_DOMINIO = {
    "a", "al", "algo", "ante", "como", "con", "contra", "cuando", "de", "del",
    "desde", "donde", "dos", "el", "ella", "ellas", "ellos", "en", "entre", "es",
    "esa", "ese", "eso", "esta", "estas", "este", "esto", "estos", "fue", "ha",
    "hasta", "la", "las", "le", "les", "lo", "los", "mas", "me", "mi", "mis",
    "mucho", "muy", "nada", "ni", "nos", "o", "otra", "otro", "para",
    "pero", "poco", "por", "que", "se", "sin", "sobre", "su", "sus", "te",
    "todo", "todos", "tu", "tus", "un", "una", "uno", "unos", "unas", "y", "ya", "yo",
}


def normalizar_texto(texto: str) -> str:
    """Pasa a minusculas, quita tildes y signos, y normaliza espacios."""
    texto = (texto or "").lower()
    texto = unicodedata.normalize("NFD", texto)
    texto = texto.encode("ascii", "ignore").decode("utf-8")
    texto = re.sub(r"[^a-z0-9\s]", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


def tokenizar_texto(texto: str) -> list[str]:
    return TOKENIZER.tokenize(normalizar_texto(texto))


def quitar_stopwords(tokens: list[str]) -> list[str]:
    return [token for token in tokens if token not in STOPWORDS_DOMINIO]


def aplicar_stemming(tokens: list[str]) -> list[str]:
    return [STEMMER.stem(token) for token in tokens]


def preprocesar_texto(texto: str) -> str:
    tokens = quitar_stopwords(tokenizar_texto(texto))
    return " ".join(aplicar_stemming(tokens))


class NLPClassifier:
    """Carga el Pipeline entrenado y aplica el umbral de confianza."""

    def __init__(self, model_path: str | Path, threshold: float = 0.28):
        self.model_path = Path(model_path)
        self.threshold = float(threshold)
        self.pipeline = joblib.load(self.model_path)
        self.classes = list(getattr(self.pipeline, "classes_", []))

    def predict(self, mensaje: str, threshold: float | None = None) -> dict:
        umbral = self.threshold if threshold is None else float(threshold)
        procesado = preprocesar_texto(mensaje)
        if not procesado.strip():
            return {"intencion": "desconocida", "confianza": 0.0, "procesado": procesado}
        probabilities = self.pipeline.predict_proba([procesado])[0]
        index = int(max(range(len(probabilities)), key=probabilities.__getitem__))
        confianza = float(probabilities[index])
        intencion = str(self.pipeline.classes_[index])
        if confianza < umbral:
            return {"intencion": "desconocida", "confianza": confianza, "procesado": procesado}
        return {"intencion": intencion, "confianza": confianza, "procesado": procesado}
