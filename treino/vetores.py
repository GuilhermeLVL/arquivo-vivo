"""Vetores dos extratos (E5) e a tabela de palavras que imita o E5. Grava os três arquivos que o motor usa.

python treino/vetores.py PASTA_DO_E5
"""
import json
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from aprender import DIM, base_comum, esparsa, quantizar, treinar, unidade  # noqa: E402
from e5 import E5  # noqa: E402
from gerar import frases, vocabulario  # noqa: E402
from scipy import sparse  # noqa: E402

from arquivo.motor import DADOS, ler_linhas  # noqa: E402

PALAVRAS = 16000


def ficha(d):
    """Objeto, órgão, empresa e números numa frase só: ajuda as perguntas específicas."""
    n = re.search(r"(?i)contrato[^.]{0,60}?n?[ºo°.]*\s*(\d[\d.]*\s*/\s*\d{2,4})", d["texto"])
    p = re.search(r"(?i)processo[^\d]{0,20}([\d.\-/]{8,40})", d["texto"])
    return (f"{d['objeto'][:500]}. Órgão: {d['orgao']}. Empresa: {d['empresa']}. "
            f"Contrato {n[1] if n else ''}. Processo {p[1] if p else ''}.")


def vetores_dos_extratos(e5, docs):
    """Soma de três leituras do mesmo extrato: objeto, ficha e texto inteiro. Escolhida no ajuste."""
    partes = ([d["objeto"] for d in docs], [ficha(d) for d in docs], [d["texto"] for d in docs])
    return unidade(sum(e5(["passage: " + t for t in p], 16) for p in partes))


def main():
    e5 = E5(sys.argv[1])
    cache = Path(__file__).parent / "cache"
    cache.mkdir(exist_ok=True)
    docs = ler_linhas(DADOS / "extratos.jsonl")
    ajuste = [q for q in ler_linhas(DADOS / "perguntas.jsonl") if q["grupo"] == "ajuste"]
    w = vetores_dos_extratos(e5, docs)
    np.save(cache / "extratos.npy", w)
    vocab, forma = vocabulario(docs, ajuste)
    fr = frases(docs, forma)
    f = np.concatenate([e5(["query: " + x for x in fr[a : a + 4000]], 64) for a in range(0, len(fr), 4000)])
    md, mq, p = base_comum(w, f, DIM)
    dv, tf = unidade((w - md) @ p), unidade((f - mq) @ p)
    vocab = vocab[:PALAVRAS]
    x = esparsa(fr, {t: i for i, t in enumerate(vocab)})
    ok = np.asarray(x.sum(1)).ravel() > 0
    x, tf = x[ok], tf[ok]
    longa = np.asarray(x.sum(1)).ravel() >= 4  # frases compridas contam mais: a pergunta de verdade é comprida
    x = sparse.vstack([x] + [x[longa]] * 3).tocsr()
    tf = np.concatenate([tf] + [tf[longa]] * 3)
    vazio = np.zeros(0, int)
    t = treinar(x, tf, x[:0], tf[:0], vazio, dv, np.arange(len(docs)), passos=1500, lr=0.01)
    q, escala = quantizar(t)
    qd, _ = quantizar(dv)
    (DADOS / "vetores-palavras.bin").write_bytes(escala.astype("<f4").tobytes() + q.tobytes())
    (DADOS / "vetores-docs.bin").write_bytes(qd.tobytes())
    (DADOS / "vocabulario.json").write_text(json.dumps(vocab, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    main()
