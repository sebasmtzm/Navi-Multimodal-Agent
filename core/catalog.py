"""Catalogo de productos y reglas de dominio de Navi."""

from __future__ import annotations

import json
from pathlib import Path

from core.nlp import normalizar_texto

DOMAIN_SIGNALS = (
    "gift card", "tarjeta de regalo", "devol", "factura", "facturacion",
    "envio", "paqueteria", "vacante", "trabajo", "curriculum", "sucursal",
    "estacionamiento", "contrasena", "recuperar cuenta", "cancelar cuenta",
    "reembolso", "meses sin intereses", "apartar", "rentar", "boletos",
)


class Catalog:
    """Acceso a productos, precios, stock y mapeo visual."""

    def __init__(self, catalog_path: str | Path):
        self.catalog_path = Path(catalog_path)
        raw = json.loads(self.catalog_path.read_text(encoding="utf-8"))
        self.productos: dict = raw["catalogo"]
        self.clase_visual_a_catalogo: dict = raw["clase_visual_a_catalogo"]
        self.claves_producto = [
            (normalizar_texto(palabra), producto)
            for producto, datos in self.productos.items()
            for palabra in datos.get("palabras", [])
        ]

    def get(self, producto: str | None) -> dict | None:
        if producto is None:
            return None
        return self.productos.get(producto)

    def validar_producto(self, producto: str | None) -> str | None:
        if producto is None:
            return None
        return producto if producto in self.productos else None

    def producto_por_clase(self, clase_visual: str | None) -> str | None:
        if clase_visual is None:
            return None
        return self.clase_visual_a_catalogo.get(clase_visual)

    def detectar_producto_texto(self, mensaje: str) -> str | None:
        texto = " " + normalizar_texto(mensaje) + " "
        mejor_producto = None
        mejor_largo = 0
        for clave, producto in self.claves_producto:
            if " " + clave + " " in texto and len(clave) > mejor_largo:
                mejor_producto = producto
                mejor_largo = len(clave)
        return mejor_producto

    def es_fuera_de_dominio(self, mensaje: str) -> bool:
        texto = " " + normalizar_texto(mensaje) + " "
        return any(signal in texto for signal in DOMAIN_SIGNALS)

    def listar_productos(self) -> list[str]:
        return list(self.productos.keys())
