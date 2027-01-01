"""Gera a pasta que a demo do navegador carrega, a partir dos mesmos arquivos que a API usa."""

from __future__ import annotations

import argparse
import json
import shutil
from collections import Counter, defaultdict
from pathlib import Path

from .motor import DADOS, ler_linhas
from .preparar import chave
from .temas import TEMAS

CAMPOS = ("id", "titulo", "objeto", "texto", "valor", "onde", "orgao", "empresa", "ano", "tema", "pdf")
FONTE = {
    "nome": "DiarioOficial-Contratos-BR-GT", "autor": "Gustavo Valentim", "licenca": "CC BY 4.0",
    "url": "https://huggingface.co/datasets/valxntim/DiarioOficial-Contratos-BR-GT",
    "nota": "As perguntas foram escritas por Llama 3.1. Nomes de pessoas foram retirados dos extratos.",
}


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--saida", required=True)
    saida = Path(a.parse_args().saida)
    docs = ler_linhas(DADOS / "extratos.jsonl")
    mapa = json.loads((DADOS / "mapa.json").read_text(encoding="utf-8"))
    objetos = Counter(chave(d["objeto"]) for d in docs)
    gemeos = defaultdict(list)
    for i, d in enumerate(docs):
        gemeos[d["gemeo"]].append(i)
    temas = Counter(d["tema"] for d in docs)
    dados = {
        "docs": [{**{c: d[c] for c in CAMPOS}, "repetido": objetos[chave(d["objeto"])], "p": p3, "p2": p2}
                 for d, (p3, p2) in zip(docs, mapa, strict=True)],
        "temas": [{"id": k, "nome": n, "n": temas[k]} for k, (n, _) in enumerate(TEMAS)],
        "medidas": json.loads((DADOS / "medidas.json").read_text(encoding="utf-8")),
        "referencia": json.loads((DADOS / "referencia_e5.json").read_text(encoding="utf-8")),
        "fonte": FONTE,
    }
    perguntas = defaultdict(list)
    for q in ler_linhas(DADOS / "perguntas.jsonl"):
        iguais = [i for i in gemeos[docs[q["i"]]["gemeo"]] if i != q["i"]]
        perguntas[q["grupo"]].append({"q": q["q"], "i": q["i"], "base": q["base"], **({"iguais": iguais} if iguais else {})})
    sem = defaultdict(list)
    for q in ler_linhas(DADOS / "sem_base.jsonl"):
        sem[q["grupo"]].append(q["q"])

    def gravar(nome: str, o: object) -> None:
        (saida / nome).write_text(json.dumps(o, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    gravar("dados.json", dados)
    gravar("perguntas.json", {**perguntas, "semBase": sem})
    gravar("modelo.json", json.loads((DADOS / "modelo.json").read_text(encoding="utf-8")))
    for n in ("vocabulario.json", "vetores-palavras.bin", "vetores-docs.bin"):
        shutil.copyfile(DADOS / n, saida / n)
    shutil.copyfile(DADOS.parent / "navegador" / "motor.js", saida / "motor.js")


if __name__ == "__main__":
    main()
