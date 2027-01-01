"""Reordenador: olha de perto os primeiros da híbrida e decide a ordem final.

São 14 sinais simples e um peso para cada um, aprendidos nas perguntas do ajuste.
Simples de propósito: dá para ler os pesos e a conta é igual em Python e no navegador.
"""

from __future__ import annotations

import math

from .palavra import Palavra
from .texto import FORMULA, termos

CANDIDATOS = 30
SINAIS = (
    "palavra", "significado", "distancia_do_melhor_significado", "posicao_palavra", "posicao_significado",
    "cobre_pergunta", "cobre_no_objeto", "numeros_batem", "numeros_faltam", "empresa_na_pergunta",
    "objeto_na_pergunta", "pares_no_texto", "pares_no_objeto", "palavra_com_numero",
)


def pares(ts: list[str]) -> set[str]:
    return {f"{a} {b}" for a, b in zip(ts, ts[1:], strict=False)}


class Fichas:
    """O que se precisa saber de cada extrato, calculado uma vez."""

    def __init__(self, docs: list[dict]):
        self.itens = []
        for d in docs:
            t, o = termos(d["texto"]), termos(d["objeto"])
            self.itens.append((set(t) | set(o), set(o), set(termos(d["empresa"])), pares(t), pares(o)))


def sinais(pergunta: str, cand: list[int], pal, sig, palavra: Palavra, fichas: Fichas) -> list[list[float]]:
    ts = termos(pergunta)
    unicos = sorted(set(ts) - FORMULA)
    falta = math.log(1 + (palavra.n + 0.5) / 0.5)
    peso = {t: palavra.idf(t) or falta for t in unicos}
    total = sum(peso.values()) or 1.0
    nums = [t for t in unicos if t[0].isdigit()]
    ps = pares(ts)
    maxp = max(pal) or 1.0
    maxs = max(sig)
    op = {i: k for k, i in enumerate(sorted(cand, key=lambda i: (-pal[i], i)))}
    os_ = {i: k for k, i in enumerate(sorted(cand, key=lambda i: (-sig[i], i)))}
    conj = set(unicos)
    saida = []
    for i in cand:
        tudo, obj, emp, pt, po = fichas.itens[i]
        nb = sum(t in tudo for t in nums) / len(nums) if nums else 0.0
        pobj = sum(palavra.idf(t) for t in sorted(obj))
        saida.append([
            pal[i] / maxp, sig[i], sig[i] - maxs, 1 / (op[i] + 1), 1 / (os_[i] + 1),
            sum(peso[t] for t in unicos if t in tudo) / total,
            sum(peso[t] for t in unicos if t in obj) / total,
            nb, 1 - nb if nums else 0.0,
            len(emp & conj) / len(emp) if emp else 0.0,
            sum(palavra.idf(t) for t in sorted(obj & conj)) / pobj if pobj else 0.0,
            len(ps & pt) / len(ps) if ps else 0.0, len(ps & po) / len(ps) if ps else 0.0,
            pal[i] / maxp if nums else 0.0,
        ])
    return saida
