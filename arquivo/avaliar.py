"""Refaz a tabela publicada.

uv run python -m arquivo.avaliar             imprime a tabela
uv run python -m arquivo.avaliar --gravar    guarda em dados/medidas.json
uv run python -m arquivo.avaliar --travar    falha se algum acerto ficar abaixo do publicado
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

from .motor import CAMINHOS, DADOS, Motor, ler_linhas, ordenar
from .preparar import chave

FOLGA = 0.005  # meio ponto: cobre arredondamento entre máquinas, não cobre piora


def intervalo(por_extrato: dict[int, list[float]], voltas: int = 2000) -> tuple[float, float]:
    """Sorteia extratos, e não perguntas: as 3 perguntas de um extrato acertam e erram juntas."""
    ks = sorted(por_extrato)
    soma = np.array([sum(por_extrato[k]) for k in ks])
    n = np.array([len(por_extrato[k]) for k in ks])
    ix = np.random.default_rng(0).integers(0, len(ks), (voltas, len(ks)))
    m = soma[ix].sum(1) / n[ix].sum(1)
    return round(float(np.quantile(m, 0.025)), 4), round(float(np.quantile(m, 0.975)), 4)


def resumo(pos: np.ndarray, igual: np.ndarray, donos: np.ndarray, seg: np.ndarray) -> dict:
    def ic(v):
        g = defaultdict(list)
        for d, x in zip(donos.tolist(), v.tolist(), strict=True):
            g[d].append(x)
        return intervalo(g)

    a1 = (igual < 1).astype(float)
    return {
        "n": int(len(pos)), "extratos": int(len(set(donos.tolist()))),
        "acerto1": round(float(a1.mean()), 4), "ic1": ic(a1),
        "acerto5": round(float((igual < 5).mean()), 4), "ic5": ic((igual < 5).astype(float)),
        "mrr": round(float((1 / (igual + 1)).mean()), 4),
        "exato1": round(float((pos < 1).mean()), 4), "exato5": round(float((pos < 5).mean()), 4),
        "exatoMrr": round(float((1 / (pos + 1)).mean()), 4),
        "ms": round(float(np.median(seg) * 1000), 2),
    }


def medir(motor: Motor, perguntas: list[dict]) -> tuple[dict, dict]:
    gem = np.array([d["gemeo"] for d in motor.docs])
    donos = np.array([q["i"] for q in perguntas])
    saida: dict = {}
    cru: dict = {}
    for c in CAMINHOS:
        pos, igual, seg = [], [], []
        for q in perguntas:
            t = time.perf_counter()
            notas, _ = motor.notas(q["q"], c)
            o = np.array(ordenar(notas))
            seg.append(time.perf_counter() - t)
            pos.append(int(np.argmax(o == q["i"])))
            igual.append(int(np.argmax(gem[o] == gem[q["i"]])))
        p, g, s = np.array(pos), np.array(igual), np.array(seg)
        cru[c] = {"pos": p, "igual": g}
        for grupo in ("ajuste", "prova"):
            for base in ("A", "B", "todas"):
                k = np.array([q["grupo"] == grupo and base in (q["base"], "todas") for q in perguntas])
                if k.any():
                    saida.setdefault(grupo, {}).setdefault(base, {})[c] = resumo(p[k], g[k], donos[k], s[k])
    # Objeto que se repete com outro valor: a pergunta pelo assunto não diz qual contrato quer.
    obj = [chave(d["objeto"]) for d in motor.docs]
    valores = defaultdict(set)
    for o, d in zip(obj, motor.docs, strict=True):
        valores[o].add(d["valor"])
    ambigua = np.array([len(valores[obj[q["i"]]]) > 1 for q in perguntas])
    for grupo in ("ajuste", "prova"):
        saida.setdefault("ambiguas", {})[grupo] = {}
        for base in "AB":
            k = np.array([q["grupo"] == grupo and q["base"] == base for q in perguntas])
            saida["ambiguas"][grupo][base] = {
                "n": int((k & ambigua).sum()), "de": int(k.sum()),
                "acerto1SemElas": {c: round(float((cru[c]["igual"][k & ~ambigua] < 1).mean()), 4) for c in CAMINHOS},
                "acerto1SoNelas": {c: round(float((cru[c]["igual"][k & ambigua] < 1).mean()), 4) for c in CAMINHOS},
            }
    return saida, cru


def diferencas(cru: dict, perguntas: list[dict], contra: str = "palavra") -> dict:
    """Ganho de cada caminho sobre a régua simples, na prova, com o mesmo sorteio por extrato."""
    saida: dict = {}
    for base in ("A", "B"):
        ks = [k for k, q in enumerate(perguntas) if q["grupo"] == "prova" and q["base"] == base]
        for c in CAMINHOS:
            if c == contra:
                continue
            g = defaultdict(list)
            for k in ks:
                g[perguntas[k]["i"]].append(float(cru[c]["igual"][k] < 1) - float(cru[contra]["igual"][k] < 1))
            m = sum(map(sum, g.values())) / len(ks)
            saida.setdefault(base, {})[c] = {"ganho1": round(m, 4), "ic": intervalo(g)}
    return saida


def medir_recusa(motor: Motor, perguntas: list[dict], sem_base: list[dict]) -> dict:
    obj = [chave(d["objeto"]) for d in motor.docs]
    gem = [d["gemeo"] for d in motor.docs]
    saida: dict = {}
    for grupo in ("ajuste", "prova"):
        qs = [q for q in perguntas if q["grupo"] == grupo]
        sb = [q for q in sem_base if q["grupo"] == grupo]
        for c in CAMINHOS:
            escritas = sum(motor.responder(q["q"], c).recusou for q in sb)
            cont = {"bem": 0, "recusou_bem": 0, "mal": 0, "recusou_mal": 0, "retirado": 0}
            for q in qs:
                notas, meio = motor.notas(q["q"], c)
                o = ordenar(notas)
                certo = gem[o[0]] == gem[q["i"]]
                r = motor.recusaria(motor.sinais_do(q["q"], c, o, meio), c)
                cont["bem" if certo else "mal"] += 1
                cont["recusou_bem" if certo else "recusou_mal"] += r
                # o mesmo acervo sem o extrato certo e sem os de objeto igual: a pergunta fica sem base
                o2 = [i for i in o if obj[i] != obj[q["i"]]]
                cont["retirado"] += motor.recusaria(motor.sinais_do(q["q"], c, o2, meio), c)
            n = len(qs)
            respondeu = n - cont["recusou_bem"] - cont["recusou_mal"]
            saida.setdefault(grupo, {})[c] = {
                "recusaCerta": [escritas, len(sb)],
                "recusaComExtratoRetirado": round(cont["retirado"] / n, 4),
                "recusaIndevida": round((cont["recusou_bem"] + cont["recusou_mal"]) / n, 4),
                "recusouEAcertaria": round(cont["recusou_bem"] / n, 4),
                "recusouEErraria": round(cont["recusou_mal"] / n, 4),
                "acertoQuandoResponde": round((cont["bem"] - cont["recusou_bem"]) / max(1, respondeu), 4),
            }
    return saida


def tabela(m: dict) -> str:
    linhas = ["| Grupo | Pergunta | Caminho | 1º lugar | Entre os 5 | MRR | 1º, mesmo extrato | ms |", "|---|---|---|---|---|---|---|---|"]
    nome = {"A": "pelo assunto", "B": "com nome ou número"}
    p = lambda v: f"{100 * v:.1f}".replace(".", ",")  # noqa: E731
    for g in ("ajuste", "prova"):
        for b in "AB":
            for c in CAMINHOS:
                x = m[g][b][c]
                linhas.append(
                    f"| {g} | {nome[b]} | {c} | {p(x['acerto1'])}% ({p(x['ic1'][0])} a {p(x['ic1'][1])}) | {p(x['acerto5'])}% "
                    f"| {x['mrr']:.3f} | {p(x['exato1'])}% | {x['ms']:.1f} |".replace("0.", "0,", 1)
                )
    return "\n".join(linhas)


def travar(novo: dict, publicado: dict) -> list[str]:
    erros = []
    for b in ("A", "B"):
        for c in CAMINHOS:
            for k in ("acerto1", "acerto5", "mrr"):
                a, p = novo["prova"][b][c][k], publicado["prova"][b][c][k]
                if a < p - FOLGA:
                    erros.append(f"{c}, base {b}, {k}: {a:.4f} abaixo do publicado {p:.4f}")
    return erros


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--dados", default=str(DADOS))
    a.add_argument("--gravar", action="store_true")
    a.add_argument("--travar", action="store_true")
    a.add_argument("--sem-recusa", action="store_true", help="pula a medida de recusa, que é a mais demorada")
    x = a.parse_args()
    p = Path(x.dados)
    motor = Motor(p)
    perguntas = ler_linhas(p / "perguntas.jsonl")
    m, cru = medir(motor, perguntas)
    m["ganhoSobrePalavra"] = diferencas(cru, perguntas)
    if not x.sem_recusa:
        m["recusa"] = medir_recusa(motor, perguntas, ler_linhas(p / "sem_base.jsonl"))
    print(tabela(m))
    print(json.dumps({k: m[k] for k in ("ganhoSobrePalavra", "ambiguas", "recusa") if k in m}, ensure_ascii=False, indent=1))
    if x.gravar:
        (p / "medidas.json").write_text(json.dumps(m, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if x.travar:
        erros = travar(m, json.loads((p / "medidas.json").read_text(encoding="utf-8")))
        for e in erros:
            print("PIOROU:", e, file=sys.stderr)
        return 1 if erros else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
