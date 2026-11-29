"""Interfaz Streamlit de Navi."""

from __future__ import annotations

import json
import os

import requests
import streamlit as st

try:
    API_URL_SECRET = st.secrets.get("API_URL", "")
except Exception:
    API_URL_SECRET = ""

API_URL = os.getenv("API_URL", API_URL_SECRET or "http://localhost:5000").rstrip("/")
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


@st.cache_resource
def api_session() -> requests.Session:
    return requests.Session()


def inicializar_estado():
    defaults = {
        "historial": [],
        "memoria": {},
        "ultima_respuesta": None,
        "api_ok": None,
        "uploader_key": 0,
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def llamar_agente(mensaje: str, archivo=None):
    session = api_session()
    data = {
        "mensaje": mensaje,
        "memoria": json.dumps(st.session_state.memoria, ensure_ascii=False),
    }
    try:
        if archivo is None:
            response = session.post(
                f"{API_URL}/agent",
                json={"mensaje": mensaje, "memoria": st.session_state.memoria},
                timeout=60,
            )
        else:
            response = session.post(
                f"{API_URL}/agent",
                data=data,
                files={"imagen": (archivo.name, archivo.getvalue(), archivo.type)},
                timeout=90,
            )
        payload = response.json()
        if not response.ok:
            return None, payload.get("error", "La API devolvio un error.")
        return payload, None
    except requests.exceptions.RequestException:
        return None, "No pude conectar con la API. Verifica que Flask y el tunel esten activos."
    except ValueError:
        return None, "La API devolvio una respuesta que no es JSON."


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
    if st.button("Verificar API"):
        try:
            health = api_session().get(f"{API_URL}/health", timeout=4).json()
            st.session_state.api_ok = health.get("estado") == "ok"
            st.success(f"API activa: {health.get('estado')}")
        except requests.exceptions.RequestException:
            st.session_state.api_ok = False
            st.error("API fuera de linea.")
    if st.session_state.api_ok is True:
        st.success("API conectada")
    elif st.session_state.api_ok is False:
        st.error("API desconectada")
    st.divider()
    st.caption(f"API: {API_URL}")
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
    st.subheader("Estado del servicio")
    if st.button("Actualizar metricas"):
        try:
            health = api_session().get(f"{API_URL}/health", timeout=4).json()
            metrics = api_session().get(f"{API_URL}/metrics", timeout=4).json()
            st.json({"health": health, "metrics": metrics})
        except requests.exceptions.RequestException:
            st.error("No se pudo consultar la API.")
    st.markdown(
        """
        **Flujo:** Streamlit -> Flask -> agente -> NLP / vision / catalogo.

        **Reglas:** el agente valida el producto en el catalogo antes de responder precio o stock.
        Las consultas fuera de dominio se derivan al equipo de tienda.
        """
    )
