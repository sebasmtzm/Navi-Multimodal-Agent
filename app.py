"""Interfaz Streamlit de Navi."""

from __future__ import annotations

import json

import streamlit as st

from agent import AgentNavi
from core.artifact_loader import ensure_artifacts
from core.catalog import Catalog
from core.nlp import NLPClassifier
from core.vision import VisionClassifier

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
        "agente_ok": None,
        "uploader_key": 0,
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def llamar_agente(mensaje: str, archivo=None):
    try:
        agente = cargar_agente()
        image_bytes = archivo.getvalue() if archivo is not None else None
        return agente.responder(
            mensaje=mensaje,
            image_bytes=image_bytes,
            memoria=st.session_state.memoria,
        ), None
    except Exception as exc:
        return None, f"No pude ejecutar el agente local: {exc}"


def mostrar_resultado(resultado: dict):
    st.session_state.ultima_respuesta = resultado
    st.session_state.memoria = resultado.get("memoria", st.session_state.memoria)
    st.session_state.historial.append(
        {
            "rol": "assistant",
            "contenido": resultado.get("respuesta", ""),
            "resultado": resultado,
        }
    )


def pintar_resultado(resultado: dict):
    st.markdown(resultado.get("respuesta", ""))
    st.markdown(
        f"**Intencion:** `{resultado.get('intencion', '-')}`  \n"
        f"**Producto:** `{resultado.get('producto') or '-'}`"
    )
    st.caption(
        f"Confianza texto: {resultado.get('confianza_texto', 0):.0%} | "
        f"Confianza imagen: {resultado.get('confianza_visual', 0):.0%} | "
        f"Fuente: {resultado.get('fuente_producto', '-')}"
    )
    with st.expander("Trazabilidad del agente"):
        for paso in resultado.get("trace", []):
            st.write(f"**{paso.get('paso')}:** {paso.get('detalle')}")


inicializar_estado()

with st.sidebar:
    st.header("Navi - Asistente Multimodal")
    st.caption("Tienda de videojuegos")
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
    st.divider()
    st.caption("Modo: local, sin API externa")
    if st.button("Borrar conversacion"):
        st.session_state.historial = []
        st.session_state.memoria = {}
        st.session_state.ultima_respuesta = None
        st.session_state.uploader_key += 1
        st.rerun()
    st.warning(
        "Navi es un prototipo educativo y puede equivocarse. No cargues imagenes con datos "
        "personales, rostros, documentos o menores. La confianza del modelo no es certeza: "
        "verifica precio y stock con la tienda antes de comprar. Si el resultado es dudoso, "
        "consulta a una persona."
    )

st.title("🎮 Asistente virtual multimodal para tienda de videojuegos")
st.caption("Navi - Chatbot de intenciones + clasificador visual + agente coordinador")
st.info(
    "Hola, soy Navi. Puedo consultar precios, existencias y horario, darte soporte tecnico "
    "o identificar un producto en una foto.\n\n"
    "Escribe tu pregunta y, si quieres, adjunta una imagen."
)

tab_agente, tab_sistema = st.tabs(["Agente", "Sistema"])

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
                mostrar_resultado(resultado)
                st.session_state.uploader_key += 1
            st.rerun()

    st.subheader("Conversacion")
    with st.container(height=430):
        if not st.session_state.historial:
            st.info("Todavia no hay mensajes. Empieza con una pregunta o una imagen.")
        for entrada in st.session_state.historial:
            with st.chat_message(entrada["rol"]):
                st.markdown(entrada["contenido"])
                resultado = entrada.get("resultado")
                if resultado:
                    pintar_resultado(resultado)

    if st.session_state.ultima_respuesta:
        st.subheader("Ultima decision del agente")
        with st.container(border=True):
            pintar_resultado(st.session_state.ultima_respuesta)

with tab_sistema:
    st.subheader("Estado del agente")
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
        **Flujo:** Streamlit -> agente -> NLP / vision / catalogo.

        **Reglas:** el agente valida el producto en el catalogo antes de responder precio o stock.
        Las consultas fuera de dominio se derivan al equipo de tienda.

        **Modo de ejecucion:** local en Streamlit Cloud; no requiere Flask ni tunel.
        """
    )
