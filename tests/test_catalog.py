import json

from core.catalog import Catalog


def test_catalogo_valida_producto_y_detecta_texto(tmp_path):
    path = tmp_path / "catalogo.json"
    path.write_text(
        json.dumps(
            {
                "catalogo": {
                    "Nintendo Switch": {
                        "clase_visual": "nintendo_switch",
                        "precio": 6999,
                        "stock": True,
                        "palabras": ["switch", "nintendo switch"],
                    }
                },
                "clase_visual_a_catalogo": {"nintendo_switch": "Nintendo Switch"},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    catalog = Catalog(path)
    assert catalog.validar_producto("Nintendo Switch") == "Nintendo Switch"
    assert catalog.validar_producto("Gift Card") is None
    assert catalog.detectar_producto_texto("cuanto cuesta la switch") == "Nintendo Switch"
    assert catalog.producto_por_clase("nintendo_switch") == "Nintendo Switch"
    assert catalog.es_fuera_de_dominio("venden gift cards")
    assert not catalog.es_fuera_de_dominio("cuanto cuesta la switch")
