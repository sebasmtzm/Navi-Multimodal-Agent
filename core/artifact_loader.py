"""Descarga y localiza los artefactos publicos de Navi."""

from __future__ import annotations

import os
import tempfile
import zipfile
from pathlib import Path

DEFAULT_ARTIFACT_URL = "https://drive.google.com/uc?id=1I9pTmFCsJwd-ZgQiSRmMg9sptGtmxua2"
DEFAULT_ARTIFACT_DIR = Path(tempfile.gettempdir()) / "navi_artefactos"
REQUIRED_FILES = (
    "navi_resnet50.keras",
    "clasificador_intenciones.joblib",
    "vectorizador_tfidf.joblib",
    "catalogo.json",
    "clases_visuales.json",
    "config.json",
    "intenciones.json",
)


def _es_raiz_artefactos(path: Path) -> bool:
    return all((path / nombre).is_file() for nombre in REQUIRED_FILES)


def _buscar_raiz(base: Path) -> Path:
    candidatos = [base, base / "navi_artefactos"]
    for candidato in candidatos:
        if _es_raiz_artefactos(candidato):
            return candidato

    for modelo in base.rglob("navi_resnet50.keras"):
        if _es_raiz_artefactos(modelo.parent):
            return modelo.parent

    raise FileNotFoundError(
        "No se encontraron todos los artefactos de Navi. "
        "Verifica que el ZIP contenga el modelo, el clasificador y la configuracion."
    )


def _descargar(zip_path: Path, url: str) -> None:
    import gdown

    zip_path.parent.mkdir(parents=True, exist_ok=True)
    resultado = gdown.download(url, str(zip_path), quiet=False)
    if resultado is None or not zip_path.is_file():
        raise RuntimeError(
            "No se pudo descargar el ZIP de artefactos. "
            "Revisa el enlace publico y la conexion a internet."
        )


def _extraer(zip_path: Path, destino: Path) -> None:
    try:
        with zipfile.ZipFile(zip_path) as archivo:
            archivo.extractall(destino)
    except zipfile.BadZipFile as exc:
        raise RuntimeError("El archivo de artefactos no es un ZIP valido.") from exc


def ensure_artifacts(
    destination: str | Path | None = None,
    url: str | None = None,
) -> Path:
    """Devuelve la carpeta con todos los artefactos, descargandola si hace falta."""

    for variable in ("NAVI_ARTIFACTS_DIR",):
        ruta = os.getenv(variable, "").strip()
        if ruta and Path(ruta).exists():
            try:
                return _buscar_raiz(Path(ruta))
            except FileNotFoundError:
                pass

    destino = Path(destination) if destination else DEFAULT_ARTIFACT_DIR
    if destino.exists():
        try:
            return _buscar_raiz(destino)
        except FileNotFoundError:
            pass

    zip_path = destino.parent / "navi_artefactos.zip"
    if not zip_path.is_file():
        _descargar(zip_path, url or os.getenv("NAVI_ARTIFACT_URL", DEFAULT_ARTIFACT_URL))

    _extraer(zip_path, destino.parent)
    return _buscar_raiz(destino.parent)
