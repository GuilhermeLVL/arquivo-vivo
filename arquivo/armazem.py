"""Onde ficam os vetores. Duas versões com a mesma interface: memória e Postgres com pgvector.

O motor só precisa da nota de significado de cada extrato. Trocar o armazém não muda o resultado,
e há um teste que confere isso quando existe um banco.
"""

from __future__ import annotations

import os
from typing import Protocol

import numpy as np

DIM = 128


class Armazem(Protocol):
    def gravar(self, vetores: np.ndarray) -> None: ...
    def notas(self, vetor: np.ndarray) -> list[float]: ...
    def vizinhos(self, vetor: np.ndarray, k: int) -> list[tuple[int, float]]: ...


class EmMemoria:
    """Conta com todos os extratos. Para centenas ou milhares é mais rápido do que qualquer índice."""

    def __init__(self, vetores: np.ndarray | None = None):
        self.v = np.zeros((0, DIM))
        if vetores is not None:
            self.gravar(vetores)

    def gravar(self, vetores: np.ndarray) -> None:
        v = np.asarray(vetores, dtype=np.float64)
        self.v = v / np.linalg.norm(v, axis=1, keepdims=True)

    def notas(self, vetor: np.ndarray) -> list[float]:
        return (self.v @ vetor).tolist()

    def vizinhos(self, vetor: np.ndarray, k: int) -> list[tuple[int, float]]:
        s = self.notas(vetor)
        return [(i, s[i]) for i in sorted(range(len(s)), key=lambda i: (-s[i], i))[:k]]


class PgVector:
    """Os mesmos vetores numa tabela do Postgres. O índice HNSW só compensa com muito mais extratos."""

    def __init__(self, url: str, tabela: str = "extratos_vetores"):
        import psycopg
        from psycopg import sql

        self._psycopg, self._sql = psycopg, sql
        self.url = url
        self.tabela = sql.Identifier(tabela)
        self.indice = sql.Identifier(f"{tabela}_hnsw")
        with self._abrir() as c:
            c.execute("CREATE EXTENSION IF NOT EXISTS vector")
            c.execute(sql.SQL("CREATE TABLE IF NOT EXISTS {} (i integer PRIMARY KEY, v vector({}) NOT NULL)").format(
                self.tabela, sql.Literal(DIM)))

    def _abrir(self):
        return self._psycopg.connect(self.url, autocommit=False)

    @staticmethod
    def _texto(v: np.ndarray) -> str:
        return "[" + ",".join(f"{x:.8g}" for x in v) + "]"

    def gravar(self, vetores: np.ndarray) -> None:
        v = np.asarray(vetores, dtype=np.float64)
        v = v / np.linalg.norm(v, axis=1, keepdims=True)
        with self._abrir() as c, c.cursor() as cur:
            cur.execute(self._sql.SQL("TRUNCATE {}").format(self.tabela))
            with cur.copy(self._sql.SQL("COPY {} (i, v) FROM STDIN").format(self.tabela)) as cp:
                for i, x in enumerate(v):
                    cp.write_row((i, self._texto(x)))
            cur.execute(self._sql.SQL("CREATE INDEX IF NOT EXISTS {} ON {} USING hnsw (v vector_cosine_ops)").format(
                self.indice, self.tabela))

    def notas(self, vetor: np.ndarray) -> list[float]:
        with self._abrir() as c:
            return [float(r[0]) for r in c.execute(
                self._sql.SQL("SELECT -(v <#> %s::vector) FROM {} ORDER BY i").format(self.tabela), (self._texto(vetor),))]

    def vizinhos(self, vetor: np.ndarray, k: int) -> list[tuple[int, float]]:
        with self._abrir() as c:
            return [(int(i), float(s)) for i, s in c.execute(
                self._sql.SQL("SELECT i, 1 - (v <=> %s::vector) FROM {} ORDER BY v <=> %s::vector, i LIMIT %s").format(self.tabela),
                (self._texto(vetor), self._texto(vetor), k))]


def abrir_armazem(vetores: np.ndarray) -> Armazem:
    """ARQUIVO_PG_URL aponta para um Postgres com pgvector. Sem ela, tudo fica em memória."""
    url = os.environ.get("ARQUIVO_PG_URL")
    if not url:
        return EmMemoria(vetores)
    a = PgVector(url)
    a.gravar(vetores)
    return a
