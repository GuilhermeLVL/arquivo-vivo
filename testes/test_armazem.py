"""Memória contra pgvector. O teste do banco só roda com ARQUIVO_PG_URL."""

import os

import numpy as np
import pytest

from arquivo.armazem import EmMemoria, PgVector
from arquivo.motor import Motor

URL = os.environ.get("ARQUIVO_PG_URL")


def test_memoria_devolve_o_proprio_vetor(motor):
    a = EmMemoria(motor.significado.docs)
    i, s = a.vizinhos(motor.significado.docs[42], 3)[0]
    assert i == 42 and s == pytest.approx(1)


@pytest.mark.skipif(not URL, reason="sem ARQUIVO_PG_URL")
def test_pgvector_da_o_mesmo_resultado(motor, perguntas):
    pg = PgVector(URL, "teste_vetores")
    pg.gravar(motor.significado.docs)
    m2 = Motor()
    m2.significado.armazem = pg
    for q in perguntas[::101]:
        v = motor.significado.vetor(q["q"])
        assert pg.notas(v) == pytest.approx(motor.significado.armazem.notas(v), abs=1e-5)
        assert [i for i, _ in motor.buscar(q["q"], "reordenada")][:3] == [i for i, _ in m2.buscar(q["q"], "reordenada")][:3]
    v = np.asarray(motor.significado.docs[7])
    assert pg.vizinhos(v, 1)[0][0] == 7
