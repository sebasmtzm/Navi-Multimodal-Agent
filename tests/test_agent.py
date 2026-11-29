import json

from agent import AgentNavi, crear_memoria
from core.catalog import Catalog


class FakeNLP:
    def predict(self, mensaje, threshold=None):
        texto = mensaje.lower()
        if "gift" in texto or "devol" in texto:
            return {"intencion": "fuera_de_dominio", "confianza": 0.9}
        if "stock" in texto or "existencia" in texto:
            return {"intencion": "consultar_stock", "confianza": 0.9}
        if "descompuso" in texto or "reparan" in texto:
            return {"intencion": "soporte_tecnico", "confianza": 0.9}
        if "precio" in texto or "cuesta" in texto:
            return {"intencion": "consultar_precio", "confianza": 0.9}
        return {"intencion": "desconocida", "confianza": 0.1}


class FakeVision:
    def predict(self, image_bytes):
        return {"clase_visual": "nintendo_switch", "producto": "Nintendo Switch", "confianza": 0.95}


def make_catalog(tmp_path):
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
            }
        ),
        encoding="utf-8",
    )
    return Catalog(path)


def test_texto_y_validacion_de_catalogo(tmp_path):
    agent = AgentNavi(FakeNLP(), FakeVision(), make_catalog(tmp_path))
    result = agent.responder("Cuanto cuesta la Nintendo Switch?")
    assert result["intencion"] == "consultar_precio"
    assert result["producto"] == "Nintendo Switch"
    assert "6,999" in result["respuesta"]


def test_fuera_de_dominio_no_consulta_stock(tmp_path):
    agent = AgentNavi(FakeNLP(), FakeVision(), make_catalog(tmp_path))
    result = agent.responder("Venden gift cards?")
    assert result["intencion"] == "fuera_de_dominio"
    assert result["producto"] is None
    assert "catalogo" in result["respuesta"].lower()


def test_memoria_stock_y_foto(tmp_path):
    agent = AgentNavi(FakeNLP(), FakeVision(), make_catalog(tmp_path))
    memoria = crear_memoria()
    pending = agent.responder("Tienen stock?", memoria=memoria)
    assert pending["intencion"] == "consultar_stock"
    result = agent.responder("", image_bytes=b"fake", memoria=pending["memoria"])
    assert result["intencion"] == "consultar_stock"
    assert result["producto"] == "Nintendo Switch"
    assert "existencia" in result["respuesta"].lower()
