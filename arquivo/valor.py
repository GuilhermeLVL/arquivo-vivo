"""Lê o valor do contrato direto do texto, por regra. Serve para conferir o conjunto e para extratos novos."""

from __future__ import annotations

import re

_NUM = r"(?:R\s?\$\s*)*:?\s*(\d{1,3}(?:[.,]\d{3})*[.,]\d{2}|\d{1,3}(?:\.\d{3})+|\d+[.,]\d{2})(?!\d|[.,]\d|/)"
_DINHEIRO = re.compile(r"R\s?\$\s*\$?\s*(\d[\d.,]*\d)")
_ROTULOS = [
    re.compile(p + r"[^;]{0,60}?" + _NUM, re.I)
    for p in (
        r"valor\s+(?:total|global)(?:\s+estimado)?(?:\s+d[oe]\s+(?:presente\s+)?(?:contrato|ajuste))?",
        r"valor\s+(?:estimado\s+)?(?:anual\s+)?d[oe]\s+(?:presente\s+)?(?:contrato|ajuste)",
        r"d[oe]\s+valor\s*:", r"\bvalor(?:es)?\b\s*(?:estimado|total)?\s*:?", r"no\s+valor\s+(?:total\s+|global\s+)?de",
    )
]


def achar_valor(texto: str) -> tuple[str, int, int] | None:
    """Número como está escrito e onde fica. Nada de dinheiro no texto: None."""
    for p in _ROTULOS:
        m = p.search(texto)
        if m:
            return m[1], m.start(1), m.end(1)
    m = _DINHEIRO.search(texto)
    return (m[1], m.start(1), m.end(1)) if m else None
