import copy
import json

from arquivo.avaliar import intervalo, travar
from arquivo.motor import DADOS

MEDIDAS = json.loads((DADOS / "medidas.json").read_text(encoding="utf-8"))


def test_trava_pega_piora():
    pior = copy.deepcopy(MEDIDAS)
    assert travar(pior, MEDIDAS) == []
    pior["prova"]["A"]["reordenada"]["acerto1"] -= 0.02
    assert len(travar(pior, MEDIDAS)) == 1


def test_intervalo_sorteia_por_extrato():
    # três perguntas que acertam juntas valem como um caso só, então o intervalo é mais largo
    junto = {i: [float(i % 2)] * 3 for i in range(40)}
    solto = {i: [float(i % 2)] for i in range(120)}
    a, b = intervalo(junto), intervalo(solto)
    assert a[1] - a[0] > b[1] - b[0]
