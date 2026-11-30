"""Agente hibrido que coordina texto, vision y catalogo."""

from __future__ import annotations

import copy
import random

from core.catalog import Catalog
from core.nlp import NLPClassifier
from core.vision import VisionClassifier


def crear_memoria() -> dict:
    return {
        "ultima_intencion": None,
        "ultimo_producto": None,
        "turnos": 0,
        "historial": [],
    }


class AgentNavi:
    """Percibe, decide y actua combinando NLP, vision y catalogo."""

    def __init__(
        self,
        nlp: NLPClassifier,
        vision: VisionClassifier,
        catalog: Catalog,
        umbral_nlp: float = 0.28,
        umbral_visual: float = 0.55,
        respuestas_fallback: list[str] | None = None,
        intenciones: dict | None = None,
    ):
        self.nlp = nlp
        self.vision = vision
        self.catalog = catalog
        self.umbral_nlp = float(umbral_nlp)
        self.umbral_visual = float(umbral_visual)
        self.respuestas_fallback = respuestas_fallback or [
            "No estoy seguro de haber entendido. Puedo ayudarte con precios, existencias, "
            "horario, soporte o identificar una foto."
        ]
        self.intenciones = intenciones or {}

    def _respuesta_intencion(self, intencion: str, por_defecto: str) -> str:
        opciones = self.intenciones.get(intencion, {}).get("respuestas", [])
        return random.choice(opciones) if opciones else por_defecto

    def responder(
        self,
        mensaje: str = "",
        image_bytes: bytes | None = None,
        memoria: dict | None = None,
        umbral_nlp: float | None = None,
        umbral_visual: float | None = None,
    ) -> dict:
        memoria = copy.deepcopy(memoria) if memoria else crear_memoria()
        mensaje = (mensaje or "").strip()
        trace = []

        if mensaje:
            trace.append({"paso": "percibir", "detalle": "texto recibido"})
        if image_bytes:
            trace.append({"paso": "percibir", "detalle": "imagen recibida"})
        if not mensaje and not image_bytes:
            return {
                "respuesta": "Escribe una consulta o adjunta una imagen para poder ayudarte.",
                "intencion": "desconocida",
                "producto": None,
                "confianza_texto": 0.0,
                "confianza_visual": 0.0,
                "fuente_producto": "ninguna",
                "trace": trace,
                "memoria": memoria,
            }

        if mensaje:
            nlp_result = self.nlp.predict(mensaje, threshold=umbral_nlp)
            intencion = nlp_result["intencion"]
            conf_nlp = nlp_result["confianza"]
            producto_txt = self.catalog.detectar_producto_texto(mensaje)
            trace.append(
                {
                    "paso": "clasificar_texto",
                    "detalle": f"{intencion} ({conf_nlp:.1%})",
                }
            )
            if self.catalog.es_fuera_de_dominio(mensaje) and intencion != "fuera_de_dominio":
                intencion = "fuera_de_dominio"
                trace.append({"paso": "guardia_dominio", "detalle": "regla de dominio aplicada"})
            if (
                producto_txt
                and memoria.get("ultima_intencion")
                in {
                    "consultar_precio",
                    "consultar_stock",
                    "soporte_tecnico",
                }
                and intencion in {"identificar_producto", "desconocida"}
            ):
                intencion = memoria["ultima_intencion"]
                trace.append(
                    {
                        "paso": "usar_memoria",
                        "detalle": f"intencion pendiente: {intencion}",
                    }
                )
            if (
                producto_txt is None
                and memoria.get("ultimo_producto")
                and intencion
                in {
                    "consultar_precio",
                    "consultar_stock",
                    "soporte_tecnico",
                    "identificar_producto",
                }
            ):
                producto_txt = memoria["ultimo_producto"]
                trace.append(
                    {
                        "paso": "usar_memoria",
                        "detalle": f"producto recordado: {producto_txt}",
                    }
                )
        elif memoria.get("ultima_intencion") in {
            "consultar_precio", "consultar_stock", "soporte_tecnico", "identificar_producto"
        }:
            intencion = memoria["ultima_intencion"]
            conf_nlp = 1.0
            producto_txt = None
            trace.append({"paso": "usar_memoria", "detalle": f"intencion pendiente: {intencion}"})
        else:
            intencion = "identificar_producto"
            conf_nlp = 1.0
            producto_txt = None
            trace.append({"paso": "decidir", "detalle": "solo imagen: identificar producto"})

        producto_vis = None
        conf_vis = 0.0
        if image_bytes:
            try:
                vision_result = self.vision.predict(image_bytes)
                conf_vis = vision_result["confianza"]
                producto_vis = vision_result["producto"]
                trace.append(
                    {
                        "paso": "clasificar_imagen",
                        "detalle": f"{vision_result['clase_visual']} ({conf_vis:.1%})",
                    }
                )
            except Exception as exc:
                trace.append({"paso": "error_visual", "detalle": str(exc)})

        if image_bytes and conf_vis < (umbral_visual or self.umbral_visual) and producto_txt is None:
            producto = None
            fuente = "visual (baja confianza)"
            respuesta = (
                f"Recibi la imagen, pero no estoy lo suficientemente seguro de que producto es "
                f"(confianza: {conf_vis:.1%}). Podrias tomar una foto mas clara o escribir su nombre?"
            )
            return self._guardar(
                memoria, mensaje, image_bytes, intencion, producto, fuente, conf_nlp, conf_vis,
                respuesta, trace + [{"paso": "decidir", "detalle": "pedir otra imagen"}]
            )

        if producto_vis is not None and conf_vis >= (umbral_visual or self.umbral_visual):
            producto = producto_vis
            fuente = f"visual ({conf_vis:.1%})"
        else:
            producto = producto_txt
            fuente = "texto" if producto_txt else "ninguna"

        producto = self.catalog.validar_producto(producto)
        if producto is None and fuente == "texto":
            fuente = "ninguna"
        trace.append(
            {
                "paso": "validar_producto",
                "detalle": producto or "sin producto valido en catalogo",
            }
        )

        respuesta = self._construir_respuesta(intencion, producto, fuente)
        trace.append({"paso": "actuar", "detalle": "respuesta generada"})
        return self._guardar(
            memoria, mensaje, image_bytes, intencion, producto, fuente, conf_nlp, conf_vis,
            respuesta, trace
        )

    def _construir_respuesta(self, intencion: str, producto: str | None, fuente: str) -> str:
        productos = ", ".join(self.catalog.listar_productos())
        if intencion == "fuera_de_dominio":
            if producto:
                return (
                    f"Veo **{producto}**, pero esa consulta esta fuera de lo que puedo resolver. "
                    f"Puedo ayudarte con precios, existencias, horario, soporte o identificacion. "
                    f"El catalogo maneja: {productos}. Para gift cards, devoluciones, facturas o envios, "
                    "necesitas al equipo de la tienda."
                )
            return (
                "Esa consulta esta fuera de lo que puedo resolver. Puedo ayudarte con precios, "
                f"existencias, horario, soporte o identificacion de productos del catalogo: {productos}. "
                "Para gift cards, devoluciones, facturas o envios, necesitas al equipo de la tienda."
            )
        if intencion == "desconocida":
            if producto:
                return f"Identifique **{producto}**. Quieres revisar su precio, existencias o soporte tecnico?"
            return random.choice(self.respuestas_fallback)
        if intencion == "identificar_producto":
            if producto:
                datos = self.catalog.get(producto)
                estado = "disponible en tienda" if datos["stock"] else "agotado por el momento"
                return f"Ese producto es **{producto}**. Su precio es **${datos['precio']:,}** y esta **{estado}**."
            return "Para identificar un producto, adjunta una imagen clara de la consola o accesorio."
        if intencion == "consultar_precio":
            if producto:
                precio = self.catalog.get(producto)["precio"]
                prefijo = f"Por la imagen veo que es **{producto}**. " if "visual" in fuente else ""
                return f"{prefijo}El precio de {producto} es **${precio:,}**."
            return f"De cual producto quieres saber el precio? Manejo: {productos}."
        if intencion == "consultar_stock":
            if producto is None:
                return f"De cual producto quieres revisar existencias? Manejo: {productos}."
            datos = self.catalog.get(producto)
            prefijo = f"Identifique **{producto}** en tu foto. " if "visual" in fuente else ""
            if datos["stock"]:
                return f"{prefijo}Si, tenemos {producto} en existencia (**${datos['precio']:,}**)."
            return f"{prefijo}Por ahora no tenemos {producto} en existencia."
        if intencion == "soporte_tecnico":
            if producto:
                prefijo = f"Veo que se trata de **{producto}**. " if "visual" in fuente else ""
                return f"{prefijo}Traenos tu {producto} a la tienda para un diagnostico tecnico sin costo."
            return "Traenos tu consola o accesorio a la tienda para un diagnostico tecnico sin costo."
        return self._respuesta_intencion(intencion, "Puedo ayudarte con productos del catalogo.")

    @staticmethod
    def _guardar(
        memoria: dict,
        mensaje: str,
        image_bytes: bytes | None,
        intencion: str,
        producto: str | None,
        fuente: str,
        conf_nlp: float,
        conf_vis: float,
        respuesta: str,
        trace: list,
    ) -> dict:
        memoria["ultima_intencion"] = intencion
        if producto is not None:
            memoria["ultimo_producto"] = producto
        memoria["turnos"] = memoria.get("turnos", 0) + 1
        memoria.setdefault("historial", []).append(
            {
                "mensaje": mensaje,
                "imagen": bool(image_bytes),
                "intencion": intencion,
                "producto": producto,
                "fuente": fuente,
                "conf_nlp": conf_nlp,
                "conf_vis": conf_vis,
            }
        )
        return {
            "respuesta": respuesta,
            "intencion": intencion,
            "producto": producto,
            "confianza_texto": conf_nlp,
            "confianza_visual": conf_vis,
            "fuente_producto": fuente,
            "trace": trace,
            "memoria": memoria,
        }
