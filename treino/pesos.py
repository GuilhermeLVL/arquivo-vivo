"""Aprende os pesos do reordenador nas perguntas do ajuste, com validação por PDF."""
import numpy as np


def ajustar(X, certo, l2=1e-3, passos=600, lr=0.05):
    """X: perguntas x candidatos x sinais. certo: máscara do extrato certo. Softmax na lista inteira."""
    ok = certo.any(1)
    X, certo = X[ok], certo[ok]
    md, dp = X.mean((0, 1)), X.std((0, 1)) + 1e-9
    Z = (X - md) / dp
    w = np.zeros(X.shape[2])
    m = np.zeros_like(w)
    v = np.zeros_like(w)
    for s in range(1, passos + 1):
        z = Z @ w
        p = np.exp(z - z.max(1, keepdims=True))
        p /= p.sum(1, keepdims=True)
        a = p * certo
        a /= a.sum(1, keepdims=True) + 1e-300
        g = np.einsum("qc,qcf->f", p - a, Z) / len(Z) + l2 * w
        m = 0.9 * m + 0.1 * g
        v = 0.999 * v + 0.001 * g * g
        w -= lr * (m / (1 - 0.9**s)) / (np.sqrt(v / (1 - 0.999**s)) + 1e-9)
    return w / dp  # a média não muda a ordem
