"""Busca por palavra: BM25 com o objeto do contrato valendo mais que o resto do extrato."""

from __future__ import annotations

import math
from collections import Counter, defaultdict

from .texto import termos

K1 = 0.9
B = 0.85
PESO_OBJETO = 1.0


class Palavra:
    def __init__(self, docs: list[dict], k1: float = K1, b: float = B, peso_objeto: float = PESO_OBJETO):
        self.k1, self.b = k1, b
        self.n = len(docs)
        self.postagens: dict[str, list[tuple[int, float]]] = defaultdict(list)
        self.tamanho: list[float] = []
        for i, d in enumerate(docs):
            c: Counter[str] = Counter(termos(d["texto"]))
            tam = float(sum(c.values()))
            if peso_objeto:
                for t, f in Counter(termos(d["objeto"])).items():
                    c[t] += f * peso_objeto  # type: ignore[assignment]
            self.tamanho.append(tam)
            for t, f in c.items():
                self.postagens[t].append((i, float(f)))
        self.media = sum(self.tamanho) / max(1, self.n)

    def idf(self, termo: str) -> float:
        n = len(self.postagens.get(termo, ()))
        return math.log(1 + (self.n - n + 0.5) / (n + 0.5)) if n else 0.0

    def notas(self, pergunta: str) -> list[float]:
        s = [0.0] * self.n
        for t in sorted(set(termos(pergunta))):
            idf = self.idf(t)
            for i, f in self.postagens.get(t, ()):
                s[i] += idf * f * (self.k1 + 1) / (
                    f + self.k1 * (1 - self.b + self.b * self.tamanho[i] / self.media)
                )
        return s
