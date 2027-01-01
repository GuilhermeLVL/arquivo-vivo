"""Nome de pessoa não pode chegar ao índice nem à tela."""

import json
import re

from arquivo.limpeza import NOME_OCULTO, cortar_pessoas, donos_de_firma, juntar_linhas, limpar_cpf, ocultar_parecidos
from arquivo.motor import DADOS, ler_linhas

# Nomes inventados, no formato real dos extratos.
EXEMPLO = (
    "EXTRATO DO CONTRATO Nº 1/2021. Objeto: compra de mesas. Valor: R$ 10.000,00 (dez mil reais).\n"
    "Gestor: Fulano de Tal Júnior. Signatário pelo BRB: Beltrana da Silva; e pela Contratada: Sicrano Souza.\n"
    "Processo: 041.000/2021. As despesas correrão com base no orçamento."
)
PROIBIDO = re.compile(
    r"(?i)\bsignat[aá]ri[oa]s?\b|\btestemunhas?\b|\bassinam\b|\b(?:gestor|executor|fiscal)(?:es|a|is)?\s*:|\bfiscaliza[cç][aã]o\s*:"
    r"|\bpel[ao]\s+contratad[ao]\s*:|\bpel[ao]\s+contratante\s*:|\brepresentante\s+legal\b|matr[ií]cula\s*n?[º°.]*\s*\d"
)
CPF = re.compile(r"\b[\d*]{3}\.[\d*]{3}\.[\d*]{3}-[\d*]{2}\b")


def test_corta_assinatura_e_mantem_o_contrato():
    limpo, fora = cortar_pessoas(juntar_linhas(EXEMPLO))
    assert "Fulano" not in limpo and "Beltrana" not in limpo and "Sicrano" not in limpo
    assert "compra de mesas" in limpo and "R$ 10.000,00" in limpo and "Processo: 041.000/2021" in limpo
    assert len(fora) == 1 and "Sicrano" in fora[0]


def test_cpf_e_pessoa_fisica():
    t = limpar_cpf("Partes: Governo e FULANO DE TAL SOUZA, produtor rural, CPF 123.456.789-00, como cessionário.")
    assert "FULANO" not in t and "123.456" not in t and "pessoa física" in t


def test_mei_tem_cpf_no_nome():
    assert "FULANO" not in limpar_cpf("e a empresa FULANO DE TAL SOUZA 12345678900 - MEI, nome fantasia LOJA")


def test_pergunta_com_nome_escrito_errado():
    q, n = ocultar_parecidos("Qual o valor do contrato com Fulana Carvalho Barrros?", {"fulana carvalho barros"})
    assert n == 1 and NOME_OCULTO in q and "Barrros" not in q


def test_contratado_sem_firma_e_piloto():
    t = limpar_cpf("DF-INAS na qualidade de CONTRATANTE, FULANA DE TAL SOUZA na qualidade de CONTRATADA. projeto Piloto Beltrano Souza Stock Car")
    assert "FULANA" not in t and "Beltrano" not in t and "Stock Car" in t
    firma = "na qualidade de CONTRATANTE, CLINICA SANTA CAMILA LTDA na qualidade de CONTRATADA."
    assert limpar_cpf(firma) == firma


def test_dono_de_firma_sai_da_pergunta():
    donos = donos_de_firma("Partes: PMDF x FULANO DE TAL SOUZA ME. OBJETO: congresso")
    assert donos == {"x fulano de tal souza"} or donos == {"fulano de tal souza"}
    assert "FULANO" not in ocultar_parecidos("contrato entre PMDF e FULANO DE TAL SOUZA?", donos)[0]
    assert "FULANO" in ocultar_parecidos("contrato entre PMDF e FULANO DE TAL SOUZA ME?", donos)[0]


def test_nada_de_assinatura_nos_arquivos_publicos():
    docs = ler_linhas(DADOS / "extratos.jsonl")
    assert len(docs) == 549
    for d in docs:
        for campo in ("titulo", "objeto", "texto", "empresa"):
            assert not PROIBIDO.search(d[campo]), (d["id"], campo, PROIBIDO.search(d[campo])[0])
            assert not CPF.search(d[campo]), (d["id"], campo)
    for q in ler_linhas(DADOS / "perguntas.jsonl"):
        assert not CPF.search(q["q"]), q["q"]


def test_valor_continua_no_texto():
    for d in ler_linhas(DADOS / "extratos.jsonl"):
        a, b = d["onde"]
        digitos = re.sub(r"\D", "", d["texto"][a:b])
        assert digitos and digitos.rstrip("0") == re.sub(r"\D", "", f"{d['valor']:.2f}").rstrip("0"), d["id"]


def test_titulos_cabem_na_tela():
    for d in json.loads(json.dumps(ler_linhas(DADOS / "extratos.jsonl"))):
        assert 2 < len(d["titulo"]) <= 64, d["titulo"]
