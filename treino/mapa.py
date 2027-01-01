"""Posição de cada extrato no mapa, em 3D e em 2D: vizinhos no mapa são vizinhos nos vetores do E5."""
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.manifold import TSNE

D = Path(__file__).resolve().parents[1] / "dados"
v = np.frombuffer((D / "vetores-docs.bin").read_bytes(), np.int8).reshape(-1, 128).astype(np.float64)
v /= np.linalg.norm(v, axis=1, keepdims=True)
tema = np.array([json.loads(x)["tema"] for x in (D / "extratos.jsonl").read_text(encoding="utf-8").split("\n") if x])
# um empurrão leve do tema, para as gavetas não se misturarem
v = np.hstack([v, 0.35 * np.eye(tema.max() + 1)[tema]])


def deitar(n):
    p = TSNE(n, init="pca", perplexity=20, random_state=0, metric="cosine").fit_transform(v)
    return (p - p.mean(0)) / np.abs(p - p.mean(0)).max()


p = deitar(3)
p2 = deitar(2)  # mapa plano de verdade: melhor do que jogar fora um eixo do 3D
linhas = [[[round(float(x), 3) for x in a], [round(float(x), 3) for x in b]] for a, b in zip(p, p2, strict=True)]
(D / "mapa.json").write_text(json.dumps(linhas, separators=(",", ":")) + "\n", encoding="utf-8")
viz = np.argsort(((p[:, None] - p[None]) ** 2).sum(-1), axis=1)[:, 1:6]
print("vizinhos do mesmo tema:", round(float((tema[viz] == tema[:, None]).mean()), 3), file=sys.stderr)
