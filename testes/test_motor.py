import pytest

from arquivo.motor import CAMINHOS, DADOS, ler_linhas
from arquivo.preparar import PDFS_AJUSTE, para_numero
from arquivo.significado import distancia_um
from arquivo.valor import achar_valor


@pytest.mark.parametrize("caminho", CAMINHOS)
def test_acha_o_festival_de_cinema(motor, caminho):
    i, _ = motor.buscar("festival de cinema", caminho)[0]
    assert "Cinema" in motor.docs[i]["titulo"]


def test_resposta_traz_valor_e_trecho(motor):
    r = motor.responder("Quanto custaram as chuteiras?")
    assert not r.recusou and r.valor == 510000
    assert motor.docs[r.i]["texto"][slice(*r.trecho)] == "510.000,00"


def test_recusa_o_que_nao_existe(motor):
    for q in ("Quem escreveu Dom Casmurro?", "asdfgh", ""):
        r = motor.responder(q or "zzzz")
        assert r.recusou and r.valor is None and r.motivo


def test_significado_tolera_erro_de_digitacao(motor):
    certo = motor.significado.vetor("energia eletrica")
    assert motor.significado.vetor("enrgia eletrca") @ certo > 0.95


@pytest.mark.parametrize(("a", "b", "sim"), [
    ("energi", "enrgi", True), ("energi", "enegri", True), ("energi", "enxrgo", False), ("casa", "casas", True), ("abcd", "abdc", True), ("casa", "mesa", False),
])
def test_distancia_um(a, b, sim):
    assert distancia_um(a, b) is sim and distancia_um(b, a) is sim


def test_caminho_desconhecido(motor):
    with pytest.raises(ValueError):
        motor.buscar("mesa", "magica")


def test_ajuste_e_prova_nao_dividem_pdf(motor):
    lados = {}
    for d in motor.docs:
        lados.setdefault(d["pdf"], set()).add(d["grupo"])
    assert all(len(v) == 1 for v in lados.values())
    assert len(PDFS_AJUSTE) == 36 and sum(v == {"ajuste"} for v in lados.values()) == 36


def test_pergunta_nao_carrega_a_resposta(motor, perguntas):
    import re

    for q in perguntas:
        alvo = re.sub(r"\D", "", f"{motor.docs[q['i']]['valor']:.2f}")
        assert alvo not in [re.sub(r"\D", "", n) for n in re.findall(r"\d[\d.]{2,},\d\d", q["q"])], q["q"]


@pytest.mark.parametrize(("escrito", "numero"), [
    ("R$ 287.000,00", 287000), ("651,389,71", 651389.71), ("31.730", 31730), ("5.000.00", 5000), ("3.668,25", 3668.25),
])
def test_para_numero(escrito, numero):
    assert para_numero(escrito) == numero


def test_le_o_valor_do_texto(motor):
    docs = ler_linhas(DADOS / "extratos.jsonl")
    certos = sum((v := achar_valor(d["texto"])) is not None and para_numero(v[0]) == d["valor"] for d in docs)
    assert certos / len(docs) > 0.97
