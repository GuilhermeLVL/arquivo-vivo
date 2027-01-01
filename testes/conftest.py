import pytest

from arquivo.motor import DADOS, Motor, ler_linhas


@pytest.fixture(scope="session")
def motor():
    return Motor()


@pytest.fixture(scope="session")
def perguntas():
    return ler_linhas(DADOS / "perguntas.jsonl")
