"""Log estruturado: uma linha JSON por pedido, com o tempo de cada etapa.

A pergunta não vai para o log, só o tamanho dela. Pergunta de usuário é dado do usuário.
"""

from __future__ import annotations

import json
import logging
import sys
import time

registro = logging.getLogger("arquivo")


def ligar() -> None:
    if not registro.handlers:
        h = logging.StreamHandler(sys.stdout)
        h.setFormatter(logging.Formatter("%(message)s"))
        registro.addHandler(h)
        registro.setLevel(logging.INFO)
        registro.propagate = False


def anotar(evento: str, **campos: object) -> None:
    registro.info(json.dumps({"quando": round(time.time(), 3), "evento": evento, **campos}, ensure_ascii=False))


def em_ms(tempos: dict[str, float]) -> dict[str, float]:
    return {k: round(v * 1000, 3) for k, v in tempos.items()}
