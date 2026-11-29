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

st.set_page_config(
    page_title="Navi - Asistente multimodal",
    page_icon="N",
    layout="wide",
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


inicializar_estado()

with st.sidebar:
    st.header("Navi")
    st.caption("Asistente multimodal para tienda de videojuegos")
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
    st.write("API:", API_URL)
    if st.button("Borrar conversacion"):
        st.session_state.historial = []
        st.session_state.memoria = {}
        st.session_state.ultima_respuesta = None
        st.rerun()
    st.info("No cargues imagenes con datos personales. La confianza del modelo no es certeza.")

st.title("Navi - asistente multimodal")
st.caption("Chatbot de intenciones + clasificador visual + agente coordinador")

tab_agente, tab_sistema = st.tabs(["Agente", "Sistema"])

with tab_agente:
    col_chat, col_image = st.columns([1.15, 1])

    with col_chat:
        st.subheader("Conversacion")
        for mensaje in st.session_state.historial:
            with st.chat_message(mensaje["rol"]):
                st.markdown(mensaje["contenido"])
                resultado = mensaje.get("resultado")
                if resultado:
                    c1, c2, c3 = st.columns(3)
                    c1.metric("Intencion", resultado.get("intencion", "-"))
                    c2.metric("Producto", resultado.get("producto") or "-")
                    c3.metric("Confianza texto", f"{resultado.get('confianza_texto', 0):.0%}")

        entrada = st.chat_input("Pregunta por precio, stock, horario, soporte o producto")
        if entrada:
            st.session_state.historial.append({"rol": "user", "contenido": entrada})
            with st.spinner("Navi esta pensando..."):
                resultado, error = llamar_agente(entrada)
            if error:
                st.error(error)
            else:
                mostrar_resultado(resultado)
            st.rerun()

    with col_image:
        st.subheader("Analizar imagen")
        archivo = st.file_uploader(
            "JPG, JPEG o PNG (max. 5 MB)",
            type=["jpg", "jpeg", "png"],
        )
        mensaje_imagen = st.text_input(
            "Pregunta opcional sobre la imagen",
            placeholder="Ej. Cuanto cuesta este?",
        )
        if archivo is not None:
            st.image(archivo, caption="Imagen cargada", width="stretch")
            if st.button("Enviar al agente", type="primary"):
                st.session_state.historial.append(
                    {
                        "rol": "user",
                        "contenido": mensaje_imagen or "Analiza esta imagen.",
                    }
                )
                with st.spinner("Clasificando imagen..."):
                    resultado, error = llamar_agente(mensaje_imagen, archivo)
                if error:
                    st.error(error)
                else:
                    mostrar_resultado(resultado)
                st.rerun()

    if st.session_state.ultima_respuesta:
        resultado = st.session_state.ultima_respuesta
        st.divider()
        st.subheader("Ultima decision del agente")
        st.markdown(resultado.get("respuesta", ""))
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Intencion", resultado.get("intencion", "-"))
        c2.metric("Producto", resultado.get("producto") or "-")
        c3.metric("Texto", f"{resultado.get('confianza_texto', 0):.0%}")
        c4.metric("Imagen", f"{resultado.get('confianza_visual', 0):.0%}")
        with st.expander("Trazabilidad del agente"):
            for paso in resultado.get("trace", []):
                st.write(f"**{paso.get('paso')}:** {paso.get('detalle')}")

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
