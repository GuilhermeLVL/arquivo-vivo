"""API: GET /saude, POST /buscar e POST /responder.

uv run uvicorn arquivo.api:app
"""

from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Request
from pydantic import BaseModel, Field

from . import telemetria
from .armazem import abrir_armazem
from .motor import Motor, ordenar

Caminho = Literal["palavra", "significado", "hibrida", "reordenada"]


class Pergunta(BaseModel):
    pergunta: str = Field(min_length=2, max_length=600)
    caminho: Caminho = "reordenada"


class Busca(Pergunta):
    k: int = Field(default=5, ge=1, le=20)


class Achado(BaseModel):
    id: str
    titulo: str
    orgao: str
    ano: int
    valor: float
    nota: float


class ListaDeAchados(BaseModel):
    caminho: Caminho
    achados: list[Achado]
    ms: float


class RespostaApi(BaseModel):
    recusou: bool
    motivo: str
    valor: float | None
    certeza: float
    contrato: str
    titulo: str
    trecho: str
    mesmo_objeto: int = Field(description="Quantos contratos têm exatamente este objeto. Acima de 1, vale perguntar qual.")
    ms: float


@asynccontextmanager
async def _vida(app: FastAPI):
    telemetria.ligar()
    t = time.perf_counter()
    m = Motor()
    m.significado.armazem = abrir_armazem(m.significado.docs)
    app.state.motor = m
    telemetria.anotar("pronto", extratos=len(m.docs), armazem=type(m.significado.armazem).__name__,
                      ms=round((time.perf_counter() - t) * 1000, 1))
    yield


app = FastAPI(title="Arquivo Vivo", version="1.0.0", lifespan=_vida)


@app.middleware("http")
async def _carimbar(request: Request, seguir):
    request.state.pedido = request.headers.get("x-request-id", uuid.uuid4().hex)[:64]
    r = await seguir(request)
    r.headers["x-request-id"] = request.state.pedido
    return r


@app.get("/saude")
def saude(request: Request) -> dict:
    m: Motor = request.app.state.motor
    return {"ok": True, "extratos": len(m.docs), "armazem": type(m.significado.armazem).__name__}


@app.post("/buscar")
def buscar(p: Busca, request: Request) -> ListaDeAchados:
    m: Motor = request.app.state.motor
    t = time.perf_counter()
    notas, meio = m.notas(p.pergunta, p.caminho)
    achados = [
        Achado(nota=round(notas[i], 4), **{c: m.docs[i][c] for c in ("id", "titulo", "orgao", "ano", "valor")})
        for i in ordenar(notas)[: p.k]
    ]
    ms = (time.perf_counter() - t) * 1000
    telemetria.anotar("buscar", pedido=request.state.pedido, caminho=p.caminho, letras=len(p.pergunta),
                      primeiro=achados[0].id, ms=round(ms, 3), etapas=telemetria.em_ms(meio["tempos"]))
    return ListaDeAchados(caminho=p.caminho, achados=achados, ms=round(ms, 3))


@app.post("/responder")
def responder(p: Pergunta, request: Request) -> RespostaApi:
    m: Motor = request.app.state.motor
    r = m.responder(p.pergunta, p.caminho)
    d = m.docs[r.i]
    a, b = r.trecho
    telemetria.anotar("responder", pedido=request.state.pedido, caminho=p.caminho, letras=len(p.pergunta),
                      contrato=d["id"], recusou=r.recusou, certeza=round(r.certeza, 4), etapas=telemetria.em_ms(r.tempos))
    return RespostaApi(
        recusou=r.recusou, motivo=r.motivo, valor=r.valor, certeza=round(r.certeza, 4), contrato=d["id"],
        titulo=d["titulo"], trecho="" if r.recusou else d["texto"][max(0, a - 120) : b + 40],
        mesmo_objeto=r.mesmo_objeto, ms=round(r.tempos["total"] * 1000, 3),
    )
