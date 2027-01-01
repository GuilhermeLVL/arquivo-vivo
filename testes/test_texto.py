import pytest

from arquivo.texto import normalizar, palavras, radical, termos


def test_acento_e_caixa_nao_importam():
    assert normalizar("AQUISIÇÃO Elétrica") == "aquisicao eletrica"
    assert termos("Aquisição") == termos("AQUISICAO")


@pytest.mark.parametrize(("um", "outro"), [
    ("contrato", "contratos"), ("licitação", "licitações"), ("elevador", "elevadores"), ("material", "materiais"),
    ("imóvel", "imóveis"), ("item", "itens"), ("pneu", "pneus"), ("máquina", "máquinas"),
])
def test_plural_cai_no_mesmo_radical(um, outro):
    assert radical(normalizar(um)) == radical(normalizar(outro))


def test_numeros():
    assert palavras("R$ 287.000,00") == ["r", "287000", "00"]
    assert termos("contrato nº 062/2018")[-2:] == ["62", "2018"]
    assert "0005000030703" not in termos("00050-00030703")
    assert termos("00050-00030703") == ["5000030703"]
