"""Interfaz Streamlit de Navi."""

from __future__ import annotations

import json
import os
import time

import requests
import streamlit as st

from agent import AgentNavi
from core.artifact_loader import ensure_artifacts
from core.catalog import Catalog
from core.nlp import NLPClassifier
from core.vision import VisionClassifier

try:
    API_URL_SECRET = st.secrets.get("API_URL", "")
except Exception:
    API_URL_SECRET = ""

API_URL = os.getenv("API_URL", API_URL_SECRET or "").rstrip("/")
API_TIMEOUT = (2, 90)
MAX_UPLOAD_MB = 5

st.set_page_config(
    page_title="Navi - Asistente multimodal",
    page_icon="\U0001F3AE",
    layout="wide",
)

st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.15rem;
    }
    section[data-testid="stSidebar"] > div:first-child,
    div[data-testid="stSidebarUserContent"] {
        padding-top: 1rem;
    }
    h1 {
        margin-top: 0.25rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource(show_spinner="Cargando artefactos y modelos de Navi...")
def cargar_agente() -> AgentNavi:
    artefactos = ensure_artifacts()
    config = json.loads((artefactos / "config.json").read_text(encoding="utf-8"))
    intenciones = json.loads((artefactos / "intenciones.json").read_text(encoding="utf-8"))
    catalogo = Catalog(artefactos / "catalogo.json")
    nlp = NLPClassifier(
        artefactos / "clasificador_intenciones.joblib",
        threshold=config.get("umbral_nlp", 0.28),
    )
    vision = VisionClassifier(
        artefactos / "navi_resnet50.keras",
        artefactos / "clases_visuales.json",
        catalogo,
        threshold=config.get("umbral_visual", 0.55),
    )
    return AgentNavi(
        nlp=nlp,
        vision=vision,
        catalog=catalogo,
        umbral_nlp=config.get("umbral_nlp", 0.28),
        umbral_visual=config.get("umbral_visual", 0.55),
        respuestas_fallback=config.get("respuestas_fallback"),
        intenciones=intenciones,
    )


def inicializar_estado():
    defaults = {
        "historial": [],
        "memoria": {},
        "ultima_respuesta": None,
        "ultima_imagen": None,
        "agente_ok": None,
        "api_ok": None,
        "uploader_key": 0,
        "metricas": {
            "turnos": 0,
            "texto": 0,
            "imagen": 0,
            "errores": 0,
            "latencias": [],
        },
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def _registrar_metrica(archivo, inicio: float, error: bool = False) -> None:
    metricas = st.session_state.metricas
    metricas["turnos"] += 1
    if archivo is None:
        metricas["texto"] += 1
    else:
        metricas["imagen"] += 1
    if error:
        metricas["errores"] += 1
        return
    latencia = (time.perf_counter() - inicio) * 1000
    metricas["latencias"].append(latencia)
    metricas["latencias"] = metricas["latencias"][-100:]


def _percentil(valores: list[float], proporcion: float) -> float:
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    indice = min(len(ordenados) - 1, round((len(ordenados) - 1) * proporcion))
    return ordenados[indice]


def _llamar_api(mensaje: str, archivo=None):
    if not API_URL:
        return None, "API no configurada"
    try:
        if archivo is None:
            response = requests.post(
                f"{API_URL}/agent",
                json={"mensaje": mensaje, "memoria": st.session_state.memoria},
                timeout=API_TIMEOUT,
            )
        else:
            response = requests.post(
                f"{API_URL}/agent",
                data={
                    "mensaje": mensaje,
                    "memoria": json.dumps(
                        st.session_state.memoria,
                        ensure_ascii=False,
                    ),
                },
                files={
                    "imagen": (
                        archivo.name,
                        archivo.getvalue(),
                        archivo.type,
                    )
                },
                timeout=API_TIMEOUT,
            )
        payload = response.json()
        if not response.ok:
            return None, payload.get("error", "La API devolvio un error.")
        return payload, None
    except requests.exceptions.RequestException:
        return None, "API no disponible"
    except ValueError:
        return None, "La API devolvio una respuesta que no es JSON."


def llamar_agente(mensaje: str, archivo=None):
    inicio = time.perf_counter()
    if API_URL:
        resultado, error = _llamar_api(mensaje, archivo)
        if error is None:
            resultado["modo_ejecucion"] = "api"
            _registrar_metrica(archivo, inicio)
            return resultado, None
        trace_fallback = {
            "paso": "fallback_local",
            "detalle": f"API no disponible ({error})",
        }
    else:
        trace_fallback = None

    try:
        agente = cargar_agente()
        image_bytes = archivo.getvalue() if archivo is not None else None
        resultado = agente.responder(
            mensaje=mensaje,
            image_bytes=image_bytes,
            memoria=st.session_state.memoria,
        )
        resultado["modo_ejecucion"] = "local"
        if trace_fallback:
            resultado.setdefault("trace", []).insert(0, trace_fallback)
        _registrar_metrica(archivo, inicio)
        return resultado, None
    except Exception as exc:
        _registrar_metrica(archivo, inicio, error=True)
        return None, f"No pude ejecutar el agente local: {exc}"


def mostrar_resultado(resultado: dict, imagen: bytes | None = None):
    st.session_state.ultima_respuesta = resultado
    st.session_state.ultima_imagen = imagen
    st.session_state.memoria = resultado.get("memoria", st.session_state.memoria)
    st.session_state.historial.append(
        {
            "rol": "assistant",
            "contenido": resultado.get("respuesta", ""),
            "resultado": resultado,
            "imagen": imagen,
        }
    )


def _pintar_texto_resultado(resultado: dict):
    st.markdown(resultado.get("respuesta", ""))
    st.markdown(
        f"**Intencion:** `{resultado.get('intencion', '-')}`  \n"
        f"**Producto:** `{resultado.get('producto') or '-'}`"
    )
    modo = resultado.get("modo_ejecucion", "local")
    st.caption(
        f"Confianza texto: {resultado.get('confianza_texto', 0):.0%} | "
        f"Confianza imagen: {resultado.get('confianza_visual', 0):.0%} | "
        f"Fuente: {resultado.get('fuente_producto', '-')} | "
        f"Modo: {modo.upper()}"
    )
    with st.expander("Trazabilidad del agente"):
        for paso in resultado.get("trace", []):
            st.write(f"**{paso.get('paso')}:** {paso.get('detalle')}")


def pintar_resultado(resultado: dict, imagen: bytes | None = None):
    if imagen is None:
        _pintar_texto_resultado(resultado)
        return
    columna_texto, columna_imagen = st.columns([3, 1])
    with columna_texto:
        _pintar_texto_resultado(resultado)
    with columna_imagen:
        st.image(imagen, caption="Imagen enviada", use_container_width=True)


inicializar_estado()

with st.sidebar:
    st.header("Navi - Asistente Multimodal")
    st.caption("Tienda de videojuegos")
    if API_URL:
        st.caption("API REST configurada")
        if st.button("Verificar API"):
            try:
                health = requests.get(
                    f"{API_URL}/health",
                    timeout=(2, 4),
                ).json()
                st.session_state.api_ok = health.get("estado") == "ok"
                if st.session_state.api_ok:
                    st.success("API REST activa")
                else:
                    st.warning("La API respondio sin estado ok.")
            except requests.exceptions.RequestException:
                st.session_state.api_ok = False
                st.warning("API no disponible; se usara el agente local.")
        if st.session_state.api_ok is True:
            st.success("Modo API REST")
        elif st.session_state.api_ok is False:
            st.warning("Fallback: agente local")
        st.caption("Si la API falla, la app continua en modo local.")
    else:
        if st.button("Verificar agente"):
            try:
                cargar_agente()
                st.session_state.agente_ok = True
                st.success("Agente listo")
            except Exception as exc:
                st.session_state.agente_ok = False
                st.error(f"No se pudo cargar el agente: {exc}")
        if st.session_state.agente_ok is True:
            st.success("Agente local activo")
        elif st.session_state.agente_ok is False:
            st.error("Agente no disponible")
        st.caption("Modo: local")
    st.divider()
    if st.button("Borrar conversacion"):
        st.session_state.historial = []
        st.session_state.memoria = {}
        st.session_state.ultima_respuesta = None
        st.session_state.ultima_imagen = None
        st.session_state.uploader_key += 1
        st.rerun()
    st.warning(
        "Navi es un prototipo educativo y puede equivocarse. No cargues imagenes con datos "
        "personales, rostros, documentos o menores. La confianza del modelo no es certeza: "
        "verifica precio y stock con la tienda antes de comprar. Si el resultado es dudoso, "
        "consulta a una persona."
    )

st.title("Navi - Asistente para tienda de Videojuegos")
st.caption("Navi - Chatbot de intenciones + clasificador visual + agente coordinador")
st.info(
    "Hola, soy Navi. Puedo consultar precios, existencias y horario, darte soporte tecnico "
    "o identificar un producto en una foto.\n\n"
    "Escribe tu pregunta y, si quieres, adjunta una imagen."
)

tab_agente, tab_metricas, tab_sistema = st.tabs(["Agente", "Metricas", "Sistema"])

with tab_agente:
    with st.form("composer", clear_on_submit=True):
        mensaje = st.text_input(
            "Mensaje",
            placeholder="Ej. Cuanto cuesta este producto?",
            label_visibility="collapsed",
        )
        with st.expander("📎 Adjuntar imagen (opcional)", expanded=False):
            archivo = st.file_uploader(
                "JPG, JPEG o PNG (max. 5 MB)",
                type=["jpg", "jpeg", "png"],
                key=f"uploader_{st.session_state.uploader_key}",
                label_visibility="collapsed",
            )
        enviar = st.form_submit_button("Enviar al agente", type="primary")

    if enviar:
        if archivo is not None and archivo.size > MAX_UPLOAD_MB * 1024 * 1024:
            st.error("La imagen supera 5 MB. Carga una version mas ligera.")
        elif not mensaje.strip() and archivo is None:
            st.warning("Escribe una pregunta o adjunta una imagen.")
        else:
            texto_historial = mensaje.strip() or "Analiza esta imagen."
            st.session_state.historial.append(
                {"rol": "user", "contenido": texto_historial}
            )
            with st.spinner("Navi esta pensando..."):
                resultado, error = llamar_agente(mensaje.strip(), archivo)
            if error:
                st.error(error)
            else:
                imagen = archivo.getvalue() if archivo is not None else None
                mostrar_resultado(resultado, imagen)
                st.session_state.uploader_key += 1
            st.rerun()

    st.subheader("Conversacion")
    with st.container(height=430):
        if not st.session_state.historial:
            st.info("Todavia no hay mensajes. Empieza con una pregunta o una imagen.")
        for entrada in st.session_state.historial:
            with st.chat_message(entrada["rol"]):
                resultado = entrada.get("resultado")
                if resultado:
                    pintar_resultado(resultado, entrada.get("imagen"))
                else:
                    st.markdown(entrada["contenido"])

with tab_metricas:
    st.subheader("Metricas de validacion")
    st.caption(
        "Resultados del notebook V8. La app usa API REST si esta disponible; "
        "si no, ejecuta el agente local y muestra las mismas metricas de sesion."
    )
    texto_1, texto_2, texto_3, texto_4 = st.columns(4)
    texto_1.metric("Accuracy texto", "83 %")
    texto_2.metric("F1 ponderado", "0.84")
    texto_3.metric("F1 macro", "0.84")
    texto_4.metric("Validacion cruzada", "0.800 +/- 0.064")
    st.caption("Texto: TF-IDF + Naive Bayes, 410 frases, 82 casos de prueba. F1 fuera de dominio: 0.62.")

    visual_1, visual_2, visual_3, visual_4 = st.columns(4)
    visual_1.metric("Accuracy visual", "93.10 %")
    visual_2.metric("Precision visual", "93.68 %")
    visual_3.metric("Recall visual", "93.10 %")
    visual_4.metric("F1 visual", "93.10 %")
    st.caption("Vision: ResNet50, 29 imagenes de prueba, 5 clases.")

    st.divider()
    st.subheader("Metricas de esta sesion")
    uso = st.session_state.metricas
    uso_1, uso_2, uso_3, uso_4 = st.columns(4)
    uso_1.metric("Turnos", uso["turnos"])
    uso_2.metric("Texto", uso["texto"])
    uso_3.metric("Imagen", uso["imagen"])
    uso_4.metric("Errores", uso["errores"])
    latencias = uso["latencias"]
    lat_1, lat_2 = st.columns(2)
    lat_1.metric("Latencia p50", f"{_percentil(latencias, 0.50):.0f} ms")
    lat_2.metric("Latencia p95", f"{_percentil(latencias, 0.95):.0f} ms")
    st.caption("La primera latencia incluye la carga de artefactos y modelos.")
    if st.button("Limpiar metricas de sesion"):
        st.session_state.metricas = {
            "turnos": 0,
            "texto": 0,
            "imagen": 0,
            "errores": 0,
            "latencias": [],
        }
        st.rerun()

with tab_sistema:
    st.subheader("Estado del agente")
    if API_URL:
        if st.button("Verificar API"):
            try:
                health = requests.get(
                    f"{API_URL}/health",
                    timeout=(2, 4),
                ).json()
                st.session_state.api_ok = health.get("estado") == "ok"
                st.success(f"API REST: {health.get('estado')}")
            except requests.exceptions.RequestException:
                st.session_state.api_ok = False
                st.warning("API no disponible; la app usara el agente local.")
        st.caption("La API se consulta primero; el agente local queda como respaldo.")
    else:
        if st.button("Actualizar estado"):
            try:
                cargar_agente()
                st.session_state.agente_ok = True
                st.success("Agente local listo")
            except Exception as exc:
                st.session_state.agente_ok = False
                st.error(f"No se pudo cargar el agente: {exc}")
    st.markdown(
        """
        **Flujo:** Streamlit -> API REST (si esta disponible) -> agente -> NLP / vision / catalogo.

        **Reglas:** el agente valida el producto en el catalogo antes de responder precio o stock.
        Las consultas fuera de dominio se derivan al equipo de tienda.

        **Modo de ejecucion:** API REST con fallback local. La URL publica no depende del tunel.
        """
    )
