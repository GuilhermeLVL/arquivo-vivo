"""O motor inteiro: quatro caminhos de busca, resposta com trecho e recusa.

O mesmo motor existe em JavaScript (navegador/motor.js). Um teste compara os dois.
"""

from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass, field
from pathlib import Path

from .palavra import Palavra
from .preparar import chave
from .reordenar import CANDIDATOS, Fichas, sinais
from .significado import Significado

CAMINHOS = ("palavra", "significado", "hibrida", "reordenada")
DADOS = Path(__file__).resolve().parents[1] / "dados"

# Sinais do primeiro lugar que cada caminho pode olhar para decidir se recusa.
# A busca por palavra só enxerga palavra, a de significado só enxerga significado.
SINAIS_RECUSA = {
    "palavra": (5, 7, 8),
    "significado": (1,),
    "hibrida": (1, 5, 7, 8),
    "reordenada": (1, 5, 6, 7, 8, 10, 11, 12),
}


@dataclass
class Resposta:
    i: int
    valor: float | None
    trecho: tuple[int, int]
    certeza: float
    recusou: bool
    motivo: str
    mesmo_objeto: int = 1  # quantos contratos do acervo têm exatamente este objeto
    tempos: dict[str, float] = field(default_factory=dict)


def ler_linhas(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").split("\n") if x]


def ordenar(notas) -> list[int]:
    return sorted(range(len(notas)), key=lambda i: (-notas[i], i))


class Motor:
    def __init__(self, pasta: str | Path = DADOS, modelo: dict | None = None):
        p = Path(pasta)
        self.docs = ler_linhas(p / "extratos.jsonl")
        self.modelo = modelo or json.loads((p / "modelo.json").read_text(encoding="utf-8"))
        self.palavra = Palavra(self.docs)
        self.significado = Significado(p)
        self.fichas = Fichas(self.docs)
        objetos = [chave(d["objeto"]) for d in self.docs]
        self.repetidos = [objetos.count(o) for o in objetos]

    def notas(self, pergunta: str, caminho: str) -> tuple[list[float], dict]:
        """Nota de cada extrato e o que foi calculado no meio do caminho."""
        if caminho not in CAMINHOS:
            raise ValueError(f"caminho desconhecido: {caminho}")
        n = len(self.docs)
        t0 = time.perf_counter()
        pal = self.palavra.notas(pergunta) if caminho != "significado" else [0.0] * n
        t1 = time.perf_counter()
        sig = self.significado.notas(pergunta) if caminho != "palavra" else [0.0] * n
        t2 = time.perf_counter()
        meio = {"pal": pal, "sig": sig, "tempos": {"palavra": t1 - t0, "significado": t2 - t1}}
        if caminho == "palavra":
            return pal, meio
        if caminho == "significado":
            return sig, meio
        maxp = max(pal) or 1.0
        hib = [a / maxp + self.modelo["peso_significado"] * b for a, b in zip(pal, sig, strict=True)]
        if caminho == "hibrida":
            return hib, meio
        cand = ordenar(hib)[:CANDIDATOS]
        s = sinais(pergunta, cand, pal, sig, self.palavra, self.fichas)
        w = self.modelo["pesos_reordenador"]
        # quem fica fora dos candidatos mantém a ordem da híbrida, sempre abaixo deles
        final = [h - 1000.0 for h in hib]
        for i, x in zip(cand, s, strict=True):
            final[i] = round(sum(a * b for a, b in zip(w, x, strict=True)), 9)
        meio["tempos"]["reordenar"] = time.perf_counter() - t2
        return final, meio

    def buscar(self, pergunta: str, caminho: str = "reordenada", k: int = 10) -> list[tuple[int, float]]:
        notas, _ = self.notas(pergunta, caminho)
        return [(i, notas[i]) for i in ordenar(notas)[:k]]

    def sinais_do(self, pergunta: str, caminho: str, ordem: list[int], meio: dict, i: int | None = None) -> list[float]:
        """Os sinais do primeiro lugar (ou do extrato i), no recorte que o caminho enxerga."""
        i = ordem[0] if i is None else i
        cand = [i] + [j for j in ordem[:CANDIDATOS] if j != i]
        x = sinais(pergunta, cand, meio["pal"], meio["sig"], self.palavra, self.fichas)[0]
        return [x[k] for k in SINAIS_RECUSA[caminho]]

    def certeza(self, x: list[float], caminho: str) -> float:
        r = self.modelo["recusa"][caminho]
        return 1 / (1 + math.exp(-(r["b"] + sum(a * b for a, b in zip(r["w"], x, strict=True)))))

    def recusaria(self, x: list[float], caminho: str) -> bool:
        return self.certeza(x, caminho) < self.modelo["recusa"][caminho]["limiar"]

    def responder(self, pergunta: str, caminho: str = "reordenada") -> Resposta:
        t0 = time.perf_counter()
        notas, meio = self.notas(pergunta, caminho)
        ordem = ordenar(notas)
        i = ordem[0]
        x = self.sinais_do(pergunta, caminho, ordem, meio)
        certeza = self.certeza(x, caminho)
        if notas[i] == 0 or (caminho in ("hibrida", "reordenada") and max(meio["pal"]) == 0 and max(meio["sig"]) == 0):
            certeza = 0.0
        tempos = {**meio["tempos"], "total": time.perf_counter() - t0}
        d = self.docs[i]
        if certeza < self.modelo["recusa"][caminho]["limiar"]:
            motivo = (
                "Nenhuma palavra da pergunta está no arquivo." if certeza == 0.0
                else "O contrato mais próximo fala de outra coisa."
            )
            return Resposta(i, None, (0, 0), certeza, True, motivo, self.repetidos[i], tempos)
        return Resposta(i, d["valor"], tuple(d["onde"]), certeza, False, "", self.repetidos[i], tempos)
