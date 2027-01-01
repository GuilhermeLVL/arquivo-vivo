"""Junta tudo o que se aprende no ajuste e grava dados/modelo.json. Não abre a prova."""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pesos import ajustar  # noqa: E402
from recusa import aprender, coletar, coletar_curtas, curtas, medir  # noqa: E402
from wordfreq import top_n_list  # noqa: E402

from arquivo.motor import CAMINHOS, DADOS, Motor, ler_linhas, ordenar  # noqa: E402
from arquivo.reordenar import CANDIDATOS, SINAIS, sinais  # noqa: E402

PESO_SIGNIFICADO = 0.7  # melhor MRR médio entre A e B no ajuste, na lista 0,1 a 1,0

M = Motor(modelo={"peso_significado": PESO_SIGNIFICADO, "pesos_reordenador": [0.0] * len(SINAIS), "recusa": {}})
ajuste = [q for q in ler_linhas(DADOS / "perguntas.jsonl") if q["grupo"] == "ajuste"]
gem = np.array([d["gemeo"] for d in M.docs])
C, X = [], []
for q in ajuste:
    h, m = M.notas(q["q"], "hibrida")
    c = ordenar(h)[:CANDIDATOS]
    C.append(c)
    X.append(sinais(q["q"], c, m["pal"], m["sig"], M.palavra, M.fichas))
C, X = np.array(C), np.array(X)
certo = gem[C] == gem[np.array([q["i"] for q in ajuste])][:, None]
M.modelo["pesos_reordenador"] = [round(float(v), 6) for v in ajustar(X, certo, 1e-2)]
print({s: round(v, 2) for s, v in zip(SINAIS, M.modelo["pesos_reordenador"], strict=True)})

sem_base = [q for q in ler_linhas(DADOS / "sem_base.jsonl") if q["grupo"] == "ajuste"]
com, soltas = curtas(M, "ajuste", top_n_list("pt", 20000))
for c in CAMINHOS:
    longas = coletar(M, ajuste, sem_base, c)
    cs = coletar_curtas(M, com, soltas, c)
    r = aprender(*(np.concatenate(z) for z in zip(longas, cs, strict=True)), n_longas=len(longas[1]))
    M.modelo["recusa"][c] = r
    k = {a: round(v, 3) for a, v in medir(r, *longas).items()}
    p = 1 / (1 + np.exp(-(r["b"] + cs[0] @ np.array(r["w"]))))
    print(c, r, k, "curtas com base recusadas", round(float((p < r["limiar"])[cs[1]].mean()), 3),
          "sem base recusadas", round(float((p < r["limiar"])[cs[2] == 3].mean()), 3))
(DADOS / "modelo.json").write_text(json.dumps(M.modelo, indent=1) + "\n", encoding="utf-8")
