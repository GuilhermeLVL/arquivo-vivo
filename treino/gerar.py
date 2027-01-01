"""Frases para ensinar o modelo pequeno a imitar o E5: palavras soltas, pedaços de objeto e combinações.

Só usa texto de extrato e lista de palavras. Nenhuma pergunta da prova entra aqui.
"""
import random
import re
from collections import Counter

from wordfreq import top_n_list

from arquivo.texto import PARADA, normalizar, radical, termos

MODELOS = ("Quanto custou {}?", "Qual o valor do contrato de {}?", "Qual é o valor total {}?", "{}",
           "Quanto foi pago por {}?", "Quanto foi investido em {}?", "{} valor", "contrato para {}")


def vocabulario(docs, perguntas, n=22000):
    """radical -> forma mais comum. Primeiro o que aparece nos extratos, depois o português geral."""
    forma: dict[str, str] = {}
    c: Counter[str] = Counter()
    for t in [d["texto"] + " " + d["objeto"] for d in docs] + [p["q"] for p in perguntas]:
        for p in re.findall(r"[a-zà-úç]+", t.lower()):
            n_ = normalizar(p)
            if len(n_) > 1 and n_ not in PARADA:
                c[radical(n_)] += 1
                forma.setdefault(radical(n_), p)
    nossos = [t for t, _ in c.most_common()]
    for p in top_n_list("pt", 60000):
        q = normalizar(p)
        if len(forma) >= n:
            break
        if q.isascii() and q.isalpha() and len(q) > 2 and q not in PARADA and radical(q) not in forma:
            forma[radical(q)] = p
            nossos.append(radical(q))
    return nossos, forma


def frases(docs, forma, semente=7):
    r = random.Random(semente)
    saida = []
    for f in forma.values():
        saida.append(f)
        saida.append(r.choice(("compra de {}", "serviços de {}", "quanto custou {}?", "contrato de {}")).format(f))
    for d in docs:
        ps = d["objeto"].split()
        for _ in range(14):
            k = min(len(ps), r.choice((2, 3, 4, 6, 9, 14)))
            a = r.randrange(0, max(1, min(len(ps), 40) - k + 1))
            saida.append(r.choice(MODELOS).format(" ".join(ps[a:a + k]).strip(" ,.;")))
        saida.append(f"Qual o valor do contrato entre {d['orgao']} e {d['empresa'] or 'a empresa'}?")
        saida.append(f"{r.choice(MODELOS).format(d['titulo'].strip('…'))[:-1]} para {d['orgao']}?")
        # jeito das perguntas específicas: número, órgão, empresa e objeto juntos
        n = re.search(r"(?i)contrato[^.]{0,50}?(\d[\d.]*\s*/\s*\d{2,4})", d["texto"])
        n = n[1] if n else str(d["ano"])
        e, o = d["empresa"] or "a empresa", d["orgao"]
        for _ in range(12):
            k = min(len(ps), r.choice((5, 8, 12, 18)))
            a = r.randrange(0, max(1, min(len(ps), 30) - k + 1))
            ob = " ".join(ps[a:a + k]).strip(" ,.;")
            saida.append(r.choice((
                f"Qual é o valor total do contrato nº {n} entre {o} e {e} para {ob}?",
                f"Qual o valor destinado à contratação de {ob} pela {e}?",
                f"Qual o valor do contrato assinado entre {o} e {e}?",
                f"Quanto {o} vai pagar por {ob}?",
                f"Qual é o valor total da contratação de empresa para {ob}?",
                f"Qual é o valor do contrato de {ob} da {o}?",
                f"Qual é o custo total de {ob}?",
            )))
    pal = list(forma.values())
    for _ in range(9000):
        saida.append(r.choice(MODELOS).format(" e ".join(r.sample(pal, 2))))
        saida.append(r.choice(MODELOS).format(" ".join(r.sample(pal[:9000], 3))))
    return [s for s in dict.fromkeys(saida) if termos(s)]

