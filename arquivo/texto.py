"""Normalização em português, igual linha a linha à do motor.js."""

from __future__ import annotations

import re
import unicodedata

_PALAVRA = re.compile(r"[a-z0-9]+")
_NUMERO = re.compile(r"(?<=\d)[.\-](?=\d)")

PARADA = frozenset(
    (
        "a o as os um uma uns umas de da do das dos em na no nas nos por para pela pelo pelas pelos "
        "com sem sob sobre ao aos e ou que qual quais quanto quanta quantos quantas quem como onde "
        "se foi foram ser sera sao era esta este esse essa isso isto seu sua seus suas entre ate "
        "mais menos ja nao sim tem ter teve ha houve the of"
    ).split()
)

# Jeitos de perguntar preço. Não dizem qual é o contrato, então não contam na cobertura da pergunta.
_FORMULA = (
    "valor valores custo custos custou custaram custa custam custar custava preco "
    "precos pagar pagou pagaram pago paga pagos pagas pagamos gasto gastos "
    "gastou gastaram gastar investido investidos investida investiu investiram investimento montante quantia "
    "total totais destinado destinados destinada previsto prevista previstos orcado orcamento financeiro "
    "financeira reais dinheiro envolvido envolvida estimado estimada saiu saber quero gostaria "
    "diga informe mostre contrato contratos contratacao contratado contratada firmado assinado celebrado "
    "estabelecido governo "
    "compra compras comprar comprou compraram aquisicao aquisicoes adquirir adquiriu servico servicos prestacao fornecimento realizacao execucao empresa "
)


def sem_acento(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def normalizar(t: str) -> str:
    return sem_acento(t).lower()


def radical(p: str) -> str:
    """Tira plural e algumas terminações. Leve de propósito: errar pouco vale mais que cortar muito."""
    n = len(p)
    if n < 4 or p[0].isdigit():
        return p
    if p.endswith("oes") or p.endswith("aes") or p.endswith("aos"):
        p = p[:-3] + "ao"
    elif p.endswith("ais") and n > 4:
        p = p[:-2] + "l"
    elif (p.endswith("eis") or p.endswith("ois") or p.endswith("uis")) and n > 4:
        p = p[:-2] + "l"
    elif p.endswith("res") or p.endswith("zes") or p.endswith("ses"):
        p = p[:-2]
    elif p.endswith("ns"):
        p = p[:-2] + "m"
    elif p.endswith("s") and not p.endswith("ss") and (not p.endswith("us") or p.endswith("eus")):
        p = p[:-1]
    if len(p) > 5 and p[-1] in "aeo":
        p = p[:-1]
    return p


def palavras(t: str) -> list[str]:
    """Palavras normalizadas, com números sem ponto nem traço no meio (41/2019 vira 41 e 2019)."""
    return _PALAVRA.findall(_NUMERO.sub("", normalizar(t)))


def termos(t: str) -> list[str]:
    return [radical(p.lstrip("0") or "0") if p[0].isdigit() else radical(p)
            for p in palavras(t) if p not in PARADA]


FORMULA = frozenset(radical(p) for p in _FORMULA.split())
