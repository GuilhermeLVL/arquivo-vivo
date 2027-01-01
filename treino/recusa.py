"""Ensina cada caminho a recusar. Só com o ajuste.

Sem base de dois jeitos: 15 perguntas escritas à mão que o acervo não responde, e as perguntas do
ajuste com o extrato certo (e os de mesmo objeto) retirado da lista.
"""
import sys
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arquivo.motor import CAMINHOS, ordenar  # noqa: E402
from arquivo.preparar import chave  # noqa: E402
from arquivo.texto import termos  # noqa: E402


def curtas(motor, grupo, vocab_geral, n_soltas=200, semente=5):
    """Perguntas de uma linha, como gente digita. Com base: o miolo do título. Sem base: palavra que o acervo não tem."""
    import random

    r = random.Random(semente)
    modelos = ("Quanto custou {}?", "Qual o valor de {}?", "{}", "Quanto foi pago por {}?", "valor {}")
    com, vistos = [], set()
    for i, d in enumerate(motor.docs):
        if d["grupo"] != grupo:
            continue
        miolo = " ".join(d["titulo"].split(":")[0].strip("…").split()[: r.choice((1, 2, 3, 5))]).strip(" ,(")
        if len([t for t in termos(miolo) if not t[0].isdigit()]) and miolo not in vistos:
            vistos.add(miolo)
            com.append({"q": r.choice(modelos).format(miolo.lower()), "i": i, "miolo": miolo})
    fora = [p for p in vocab_geral if len(p) > 4 and not any(t in motor.palavra.postagens for t in termos(p))]
    sem = [{"q": r.choice(modelos).format(p)} for p in r.sample(fora, n_soltas)]
    return com, sem


def coletar_curtas(motor, com, sem, caminho):
    """Com base vale quando o primeiro lugar tem todas as palavras do miolo."""
    X, certo, tipo = [], [], []
    for q in com + sem:
        notas, meio = motor.notas(q["q"], caminho)
        o = ordenar(notas)
        X.append(motor.sinais_do(q["q"], caminho, o, meio))
        ok = "miolo" in q and set(termos(q["miolo"])) <= motor.fichas.itens[o[0]][0]
        certo.append(ok)
        tipo.append(0 if "miolo" in q else 3)
    return np.array(X), np.array(certo), np.array(tipo)


def coletar(motor, perguntas, sem_base, caminho):
    """(sinais, acertou?, tipo) para cada pergunta. tipo: 0 com base, 1 extrato retirado, 2 sem base."""
    obj = [chave(d["objeto"]) for d in motor.docs]
    gem = [d["gemeo"] for d in motor.docs]
    X, certo, tipo = [], [], []
    for q in perguntas:
        notas, meio = motor.notas(q["q"], caminho)
        o = ordenar(notas)
        X.append(motor.sinais_do(q["q"], caminho, o, meio))
        certo.append(gem[o[0]] == gem[q["i"]])
        tipo.append(0)
        o = [i for i in o if obj[i] != obj[q["i"]]]
        X.append(motor.sinais_do(q["q"], caminho, o, meio))
        certo.append(False)
        tipo.append(1)
    for q in sem_base:
        notas, meio = motor.notas(q["q"], caminho)
        X.append(motor.sinais_do(q["q"], caminho, ordenar(notas), meio))
        certo.append(False)
        tipo.append(2)
    return np.array(X), np.array(certo), np.array(tipo)


def aprender(X, certo, tipo, n_longas, indevida=0.05):
    """Logística e um limiar que aceita perder 5% das respostas que estavam certas."""
    p = np.ones(len(tipo))
    p[tipo == 2] = 0.5 * (tipo == 1).sum() / max(1, (tipo == 2).sum())
    # as curtas são poucas: juntas pesam metade das perguntas do conjunto
    curta = np.arange(len(tipo)) >= n_longas
    p[curta] = 0.5 * n_longas / max(1, curta.sum())
    usa = (tipo != 0) | certo
    m = LogisticRegression(max_iter=2000).fit(X[usa], certo[usa], sample_weight=p[usa])
    c = m.predict_proba(X)[:, 1]
    bom = (tipo == 0) & certo
    # o limiar respeita os dois jeitos de perguntar: o mais folgado dos dois vence
    lim = float(min(np.quantile(c[bom & ~curta], indevida), np.quantile(c[bom & curta], indevida)))
    return {"w": [round(float(v), 6) for v in m.coef_[0]], "b": round(float(m.intercept_[0]), 6), "limiar": round(lim, 6)}


def medir(r, X, certo, tipo):
    c = 1 / (1 + np.exp(-(r["b"] + X @ np.array(r["w"]))))
    rec = c < r["limiar"]
    return {
        "recusa_certa_escritas": float(rec[tipo == 2].mean()), "recusa_certa_retirado": float(rec[tipo == 1].mean()),
        "recusa_indevida": float(rec[tipo == 0].mean()),
        "recusa_quando_acertaria": float(rec[(tipo == 0) & certo].mean()),
        "recusa_quando_erraria": float(rec[(tipo == 0) & ~certo].mean()),
    }


__all__ = ["CAMINHOS", "coletar", "aprender", "medir"]
