"""Quanto faz o E5 inteiro (118 MB) no lugar da tabela de 2 MB. Só para comparar: não roda no navegador.

python treino/referencia.py PASTA_DO_E5
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from e5 import E5  # noqa: E402

from arquivo.avaliar import resumo  # noqa: E402
from arquivo.motor import DADOS, Motor, ler_linhas  # noqa: E402

motor = Motor()
qs = ler_linhas(DADOS / "perguntas.jsonl")
w = np.load(Path(__file__).parent / "cache" / "extratos.npy")
v = E5(sys.argv[1])(["query: " + q["q"] for q in qs])
aj = np.array([q["grupo"] == "ajuste" for q in qs])
w, v = w - w.mean(0), v - v[aj].mean(0)
w /= np.linalg.norm(w, axis=1, keepdims=True)
v /= np.linalg.norm(v, axis=1, keepdims=True)
sig = v @ w.T
pal = np.array([motor.palavra.notas(q["q"]) for q in qs])
hib = pal / (pal.max(1, keepdims=True) + 1e-12) + motor.modelo["peso_significado"] * sig
gem = np.array([d["gemeo"] for d in motor.docs])
dono = np.array([q["i"] for q in qs])
saida = {}
for nome, s in (("significado_e5_inteiro", sig), ("hibrida_e5_inteiro", hib)):
    o = np.argsort(-s, axis=1, kind="stable")
    pos, igual = (o == dono[:, None]).argmax(1), (gem[o] == gem[dono][:, None]).argmax(1)
    for g in ("ajuste", "prova"):
        for b in "AB":
            k = np.array([q["grupo"] == g and q["base"] == b for q in qs])
            r = resumo(pos[k], igual[k], dono[k], np.zeros(k.sum()))
            r.pop("ms")
            saida.setdefault(g, {}).setdefault(b, {})[nome] = r
(DADOS / "referencia_e5.json").write_text(json.dumps(saida, indent=1) + "\n", encoding="utf-8")
for g in saida:
    for b in saida[g]:
        print(g, b, {n: (x["acerto1"], x["acerto5"], x["exato1"]) for n, x in saida[g][b].items()})
