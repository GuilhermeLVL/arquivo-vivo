"""Modelo pequeno de significado: uma tabela de palavras que imita o multilingual-e5-small.

Professor: E5 (118 MB) já calculou o vetor de cada extrato e de ~70 mil frases.
Aluno: soma dos vetores das palavras da pergunta. Cabe em ~3 MB e roda no navegador.
Perda: ficar perto do professor + achar o extrato certo nas perguntas do ajuste.
"""
import sys
from pathlib import Path

import numpy as np
from scipy import sparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arquivo.texto import termos  # noqa: E402

DIM = 128


def unidade(x):
    return x / (np.linalg.norm(x, axis=1, keepdims=True) + 1e-9)


def esparsa(textos, mapa):
    lin, col = [], []
    for k, t in enumerate(textos):
        for p in set(termos(t)):
            if p in mapa:
                lin.append(k)
                col.append(mapa[p])
    return sparse.csr_matrix((np.ones(len(lin), np.float32), (lin, col)), (len(textos), len(mapa)))


def base_comum(docs_e5, frases_e5, dim=DIM):
    """Centro e direções principais: extratos pesam mais, porque é neles que se procura."""
    md, mq = docs_e5.mean(0), frases_e5.mean(0)
    a = unidade(docs_e5 - md)
    b = unidade(frases_e5[:: max(1, len(frases_e5) // 8000)] - mq)
    cov = a.T @ a / len(a) + 0.5 * b.T @ b / len(b)
    _, vec = np.linalg.eigh(cov)
    return md, mq, vec[:, ::-1][:, :dim].astype(np.float32)


def treinar(Xf, Tf, Xp, Tp, yp, docs, gemeo, *, passos=1500, lr=0.02, lam=0.35, tau=0.06, mist=0.5, semente=0, diz=True):
    """Xf/Tf: frases e alvos do professor. Xp/Tp/yp: perguntas do ajuste, alvo e extrato certo."""
    r = np.random.default_rng(semente)
    # começo: média dos alvos das frases em que a palavra aparece, mais forte nas frases curtas
    p = sparse.diags(1 / np.maximum(1, np.asarray(Xf.sum(1)).ravel()) ** 2)
    T = np.asarray((p @ Xf).T @ Tf) / (np.asarray((p @ Xf).sum(0)).ravel()[:, None] + 1e-3)
    T = T.astype(np.float32)
    m = np.zeros_like(T)
    v = np.zeros_like(T)
    mesmo = gemeo[:, None] == gemeo[None]
    for s in range(1, passos + 1):
        g = np.zeros_like(T)
        perda = []
        for X, A, n, cont in ((Xf, Tf, 512, False), (Xp, Tp, 192, True)):
            if X.shape[0] == 0:
                continue
            ix = r.integers(0, X.shape[0], n)
            x = X[ix]
            if cont:  # esconde palavras de vez em quando, para não decorar a pergunta
                x = x.copy()
                x.data = x.data * (r.random(len(x.data)) > 0.15)
            h = x @ T
            nr = np.linalg.norm(h, axis=1, keepdims=True) + 1e-6
            u = h / nr
            du = -A[ix] / n * (1.0 if not cont else mist)
            perda.append(1 - (u * A[ix]).sum(1).mean())
            if cont and lam:
                z = u @ docs.T / tau
                z -= z.max(1, keepdims=True)
                q = np.exp(z)
                q /= q.sum(1, keepdims=True)
                certo = mesmo[yp[ix]]
                alvo = q * certo
                alvo /= alvo.sum(1, keepdims=True) + 1e-12
                perda.append(-np.log((q * certo).sum(1) + 1e-12).mean())
                du = du + lam * ((q - alvo) @ docs) / tau / n
            dh = (du - (du * u).sum(1, keepdims=True) * u) / nr
            g += np.asarray(x.T @ dh)
        m = 0.9 * m + 0.1 * g
        v = 0.999 * v + 0.001 * g * g
        taxa = lr * min(1, s / 100) * (0.5 + 0.5 * np.cos(np.pi * s / passos))
        T -= taxa * (m / (1 - 0.9**s)) / (np.sqrt(v / (1 - 0.999**s)) + 1e-8)
        if diz and s % 500 == 0:
            print(s, [round(float(x), 3) for x in perda], flush=True)
    return T


def quantizar(T):
    """int8 por linha, com a escala de cada palavra guardada à parte."""
    e = np.abs(T).max(1) / 127
    return np.round(T / (e[:, None] + 1e-12)).astype(np.int8), e.astype(np.float32)
