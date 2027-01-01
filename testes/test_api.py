import json

import pytest
from fastapi.testclient import TestClient

from arquivo.api import app


@pytest.fixture(scope="module")
def cliente():
    with TestClient(app) as c:
        yield c


def test_saude(cliente):
    r = cliente.get("/saude").json()
    assert r["ok"] and r["extratos"] == 549


def test_buscar(cliente):
    r = cliente.post("/buscar", json={"pergunta": "festival de cinema", "k": 3}).json()
    assert len(r["achados"]) == 3 and "Cinema" in r["achados"][0]["titulo"] and r["ms"] > 0


def test_responder_e_recusar(cliente):
    r = cliente.post("/responder", json={"pergunta": "Quanto custaram as chuteiras?"}).json()
    assert r["valor"] == 510000 and "510.000,00" in r["trecho"] and not r["recusou"]
    r = cliente.post("/responder", json={"pergunta": "Quem escreveu Dom Casmurro?"}).json()
    assert r["recusou"] and r["valor"] is None and r["trecho"] == ""


@pytest.mark.parametrize("corpo", [{"pergunta": ""}, {"pergunta": "a" * 601}, {"pergunta": "mesa", "caminho": "magica"}, {"pergunta": "mesa", "k": 99}])
def test_entrada_ruim(cliente, corpo):
    assert cliente.post("/buscar", json=corpo).status_code == 422


def test_log_tem_tempo_por_etapa_e_nao_tem_a_pergunta(cliente):
    import logging

    linhas = []
    h = logging.Handler()
    h.emit = lambda r: linhas.append(r.getMessage())
    logging.getLogger("arquivo").addHandler(h)
    try:
        r = cliente.post("/responder", json={"pergunta": "segredo das chuteiras"}, headers={"x-request-id": "abc"})
    finally:
        logging.getLogger("arquivo").removeHandler(h)
    assert r.headers["x-request-id"] == "abc"
    d = json.loads(linhas[-1])
    assert d["pedido"] == "abc" and {"palavra", "significado", "reordenar", "total"} <= set(d["etapas"])
    assert "segredo" not in linhas[-1]
