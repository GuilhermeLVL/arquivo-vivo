"""Busca por significado: soma de vetores de palavra que imitam o multilingual-e5-small.

Os vetores dos extratos são do E5 de verdade, calculados uma vez. O da pergunta sai desta tabela,
que cabe em 2 MB, porque o modelo inteiro tem 118 MB e não caberia numa página.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .armazem import DIM, Armazem, EmMemoria
from .texto import termos


def distancia_um(a: str, b: str) -> bool:
    """Uma troca, sobra, falta ou inversão de letras."""
    if abs(len(a) - len(b)) > 1:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    if len(a) == len(b):
        return a[i + 1 :] == b[i + 1 :] or (
            i + 1 < len(a) and a[i] == b[i + 1] and a[i + 1] == b[i] and a[i + 2 :] == b[i + 2 :]
        )
    return a[i + 1 :] == b[i:] if len(a) > len(b) else a[i:] == b[i + 1 :]


class Significado:
    def __init__(self, pasta: str | Path):
        p = Path(pasta)
        self.vocab: list[str] = json.loads((p / "vocabulario.json").read_text(encoding="utf-8"))
        n = len(self.vocab)
        bruto = (p / "vetores-palavras.bin").read_bytes()
        escala = np.frombuffer(bruto, "<f4", n)
        self.tabela = np.frombuffer(bruto, np.int8, n * DIM, n * 4).reshape(n, DIM)
        self.escala = escala.astype(np.float64)
        docs = np.frombuffer((p / "vetores-docs.bin").read_bytes(), np.int8).reshape(-1, DIM).astype(np.float64)
        self.docs = docs / np.linalg.norm(docs, axis=1, keepdims=True)
        self.armazem: Armazem = EmMemoria(docs)
        self.onde = {t: i for i, t in enumerate(self.vocab)}

    def achar(self, termo: str) -> int:
        """Índice da palavra. Se não existe, aceita a mais comum a um erro de digitação."""
        k = self.onde.get(termo, -1)
        if k >= 0 or len(termo) < 5 or not termo.isalpha():
            return k
        for i, v in enumerate(self.vocab):
            if v[0] == termo[0] and len(v) > 3 and distancia_um(termo, v):
                return i
        return -1

    def vetor(self, pergunta: str) -> np.ndarray:
        """Vetor de tamanho 1, ou zeros quando nenhuma palavra é conhecida."""
        ks = sorted({k for t in set(termos(pergunta)) if (k := self.achar(t)) >= 0})
        if not ks:
            return np.zeros(DIM)
        v = (self.tabela[ks].astype(np.float64) * self.escala[ks, None]).sum(0)
        return v / (np.linalg.norm(v) + 1e-12)

    def notas(self, pergunta: str) -> list[float]:
        return self.armazem.notas(self.vetor(pergunta))
