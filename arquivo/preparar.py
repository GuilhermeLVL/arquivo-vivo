"""Do arquivo bruto do Hugging Face para os extratos limpos usados no índice e na tela.

uv run python -m arquivo.preparar --a base_a_objeto_maior.jsonl --b base_b_extrato_maior.jsonl
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from .limpeza import (
    cortar_pessoas,
    donos_de_firma,
    juntar_linhas,
    limpar_cpf,
    nomes_de_pessoa,
    ocultar_nomes,
    ocultar_parecidos,
    pessoas_contratadas,
    sem_acento,
    tirar_cargo_solto,
)
from .temas import achar_tema

# Os 36 PDFs da pasta diario_oficial_menor. Só eles podem ser usados para escolher qualquer coisa.
PDFS_AJUSTE = frozenset(
    f"DODF {x} INTEGRA.pdf"
    for x in """011 17-01-2022|019 27-01-2022|029 09-02-2018|053 18-03-2022|055 22-03-2022
071 15-04-2019|094 21-05-2019|102 01-06-2021|107 10-06-2021|109 11-06-2019|110 15-06-2021
113 18-06-2021|117 24-06-2021|123 02-07-2021|125 06-07-2021|126 07-07-2021|138 24-07-2019
143 30-07-2021|152 13-08-2019|173 14-09-2021|181 24-09-2021|184 29-09-2021|191 08-10-2021
193 09-10-2019|195 11-10-2019|207 30-10-2019|224 26-11-2019|226 06-12-2021|226 28-11-2019
232 14-12-2021|233 15-12-2021|235 17-12-2021|236 20-12-2021|242 20-12-2019|244 24-12-2019
245 27-12-2018""".replace("\n", "|").split("|")
)

# (padrão no texto sem acento, nome curto). A ordem importa: o primeiro que bate vence.
ORGAOS = [
    (r"\binas\b|instituto de assist", "INAS"),
    (r"fundacao de ensino e pesquisa|\bfepecs\b", "FEPECS"),
    (r"administracao regional|\bra-[a-z]+\b", "Administração Regional"),
    (r"defensoria publica", "Defensoria Pública"),
    (r"camara legislativa|\bcldf\b", "Câmara Legislativa"),
    (r"tribunal de contas|\btcdf\b", "Tribunal de Contas"),
    (r"procuradoria-? ?geral", "Procuradoria-Geral"),
    (r"corpo de bombeiros|\bcbmdf\b", "Corpo de Bombeiros"),
    (r"policia militar|\bpmdf\b", "Polícia Militar"),
    (r"policia civil|\bpcdf\b", "Polícia Civil"),
    (r"departamento de estradas|\bder[-/ ]?df\b|\bder\b", "DER"),
    (r"departamento de transito|\bdetran\b", "DETRAN"),
    (r"novacap|urbanizadora da nova capital", "NOVACAP"),
    (r"\bcaesb\b|saneamento ambiental", "CAESB"),
    (r"\bcebgas\b|brasiliense de gas", "CEBGAS"),
    (r"\bbrb\b|banco de brasilia", "BRB"),
    (r"\bcodhab\b|desenvolvimento habitacional", "CODHAB"),
    (r"\bcodeplan\b|companhia de planejamento", "CODEPLAN"),
    (r"\bemater\b|assistencia tecnica e extensao", "EMATER"),
    (r"\bceasa\b|centrais de abastecimento", "CEASA"),
    (r"\bmetro[-/ ]?df\b|companhia do metropolitano", "METRÔ"),
    (r"\btcb\b|transportes coletivos", "TCB"),
    (r"\bslu\b|limpeza urbana", "SLU"),
    (r"\badasa\b|agencia reguladora", "ADASA"),
    (r"\bibram\b|brasilia ambiental|meio ambiente e dos recursos", "IBRAM"),
    (r"\biprev\b|instituto de previdencia", "IPREV"),
    (r"\bfapdf\b|apoio a pesquisa", "FAPDF"),
    (r"\bprocon\b", "PROCON"),
    (r"df-? ?previcom", "DF-Previcom"),
    (r"educacao fisica da 7a regiao|cref7", "CREF7"),
    (r"jardim zoologico|\bfjzb\b", "Jardim Zoológico"),
    (r"jardim botanico de brasilia|\bjbb\b", "Jardim Botânico"),
    (r"fundacao hemocentro|\bfhb\b", "Hemocentro"),
    (r"\bfunap\b|amparo ao trabalhador preso", "FUNAP"),
    (r"terracap|companhia imobiliaria", "TERRACAP"),
    (r"casa civil|\bcaci\b", "Casa Civil"),
    (r"casa militar", "Casa Militar"),
    (r"vice-? ?governadoria", "Vice-Governadoria"),
    (r"controladoria", "Controladoria-Geral"),
    (r"estado d[ae] saude|\bses[-/ ]df\b|\bses\b", "Secretaria de Saúde"),
    (r"estado d[ae] educacao|\bseedf\b|\bsee[-/ ]df\b", "Secretaria de Educação"),
    (r"seguranca publica|\bssp[-/ ]?df\b", "Secretaria de Segurança"),
    (r"administracao penitenciaria|\bseape\b", "Secretaria Penitenciária"),
    (r"desenvolvimento social|\bsedes\b|\bsedest\w*\b", "Secretaria de Desenv. Social"),
    (r"justica e cidadania|\bsejus\b", "Secretaria de Justiça"),
    (r"estado d[ae] mulher", "Secretaria da Mulher"),
    (r"esporte|\bsel[-/ ]df\b", "Secretaria de Esporte"),
    (r"estado d[ae] turismo|\bsetur\b", "Secretaria de Turismo"),
    (r"cultura e economia criativa|estado d[ae] cultura|\bsecec\b|\bsec[-/ ]df\b", "Secretaria de Cultura"),
    (r"agricultura|\bseagri\b", "Secretaria de Agricultura"),
    (r"meio ambiente|\bsema\b", "Secretaria de Meio Ambiente"),
    (r"desenvolvimento urbano|\bseduh\b|\bsegeth\b", "Secretaria de Desenv. Urbano"),
    (r"ordem urbanistica|df[- ]legal", "DF Legal"),
    (r"transporte e mobilidade|\bsemob\b|estado d[ae] mobilidade", "Secretaria de Mobilidade"),
    (r"obras e infraestrutura|infraestrutura e servicos|\bsodf\b|\bsinesp\b", "Secretaria de Obras"),
    (r"trabalho|\bsetrab\b", "Secretaria de Trabalho"),
    (r"ciencia, tecnologia|\bsecti\b|ciencia e tecnologia", "Secretaria de Ciência"),
    (r"juventude", "Secretaria da Juventude"),
    (r"pessoa com deficiencia", "Secretaria da Pessoa com Deficiência"),
    (r"desenvolvimento economico|\bsde\b", "Secretaria de Desenv. Econômico"),
    (r"estado d[ae] economia|estado d[ae] fazenda|planejamento, orcamento|\bseec\b|\bseplag\b|\bsefp\b",
     "Secretaria de Economia"),
    (r"comunicacao|\bsecom\b", "Secretaria de Comunicação"),
    (r"estado d[ae] governo|\bsegov\b", "Secretaria de Governo"),
    (r"estado de relacoes|\bserinter\b", "Secretaria de Relações"),
    (r"\bcaixa economica", "Governo do DF"),
    (r"\bceb\b|companhia energetica", "CEB"),
]
_ORGAOS = [(re.compile(p), n) for p, n in ORGAOS]


def achar_orgao(texto: str) -> str:
    """O contratante costuma vir nos primeiros 500 caracteres, antes do objeto."""
    t = sem_acento(texto).lower()
    obj = re.search(r"\bobjeto\b", t)
    cabeca = t[: obj.start()] if obj and obj.start() > 60 else t[:500]
    # a primeira empresa de energia citada costuma ser a contratada: só vale se for a contratante
    melhor: tuple[int, str] | None = None
    for p, n in _ORGAOS:
        m = p.search(cabeca)
        if m and n not in ("CEB", "Secretaria de Trabalho", "Secretaria de Comunicação") and (
            melhor is None or m.start() < melhor[0]
        ):
            melhor = (m.start(), n)
    if melhor:
        return melhor[1]
    for alvo in (cabeca, t):
        for p, n in _ORGAOS:
            if p.search(alvo):
                return n
    return "Distrito Federal"


def para_numero(v: str) -> float:
    """'R$ 287.000,00', '651,389,71', '31.730' e '5.000.00' viram número."""
    d = re.sub(r"[^\d.,]", "", v)
    m = re.fullmatch(r"(.*?)[.,](\d{2})", d)
    inteiro, cent = (m[1], m[2]) if m else (d, "00")
    return round(int(re.sub(r"\D", "", inteiro) or 0) + int(cent) / 100, 2)


def onde_esta(texto: str, resposta: str) -> list[int]:
    """Começo e fim do valor no texto, para a tela destacar. Prefere o que vem depois de um cifrão."""
    r = resposta.replace("R$", "").strip()
    lugares = [m.start() for m in re.finditer(re.escape(r), texto)]
    a = next((i for i in lugares if re.search(r"\$\s*$", texto[:i])), lugares[0] if lugares else -1)
    return [a, a + len(r)] if a >= 0 else [0, 0]


def achar_ano(texto: str, pdf: str) -> int:
    m = re.search(
        r"(?i)assinatura\s*(?:do contrato)?\s*:?\s*(?:em\s*)?\d{1,2}\s*[/.]\s*\d{1,2}\s*[/.]\s*(20[12]\d)", texto
    )
    return int(m[1]) if m else int(re.search(r"-(20\d\d) ", pdf)[1])


_ENROLACAO = re.compile(
    r"""(?ix)^\s*(?:
      (?:o\s+)?(?:presente\s+)?(?:contrato|termo|ajuste|instrumento)\s+(?:tem\s+(?:por|como)\s+objeto|objetiva|visa)\s*:?\s*
    | (?:tem\s+(?:por|como)\s+objeto)\s*:?\s*
    | constitui\s+(?:o\s+)?objeto\s+(?:d[oe]\s+)?(?:presente\s+)?(?:contrato|instrumento)?\s*
    | (?:é\s+)?(?:a|o|as|os)\s+(?=\w{4,})
    | (?:contratacao|contratação|contrato)\s+(?:de\s+)?(?:servi[cç]os?\s+de\s+)?(?:uma\s+)?(?:pessoas?\s+jur[ií]dicas?|empresas?)\s*
        (?:\(s\)\s*)?(?:especializadas?)?\s*(?:na|no|em|para(?:\s+(?:a|o|fins\s+de))?|que)?\s+
    | (?:contratacao|contratação)\s+d[eao]s?\s+
    | (?:execu[cç][aã]o|presta[cç][aã]o|realiza[cç][aã]o),?\s*(?:pela\s+contratada,?\s*)?(?:d[eoa]s?|dos)?\s+
        (?:servi[cç]os?\s+)?(?:continuad[oa]s?\s+|cont[ií]nuos?\s+|especializad[oa]s?\s+|t[eé]cnicos?\s+)*(?:d[eo]s?\s+|em\s+|para\s+)?
    | (?:fornecimento|aquisi[cç][aã]o|compra)\s*(?:de|do|da|dos|das|:)?\s+
    | (?:de|d[ao]s?|em|na|no|para)\s+(?=\w{3}) | cont[ií]nuos?,?\s+(?:de\s+)? | (?:os\s+)?seguintes\s+itens\s*:?\s*
    | ser\s?vi[cç]os?\s+(?:de\s+)+ | servi[cç]os?\s+p[uú]blicos?\s+de\s+ | p[uú]blicos?\s+de\s+
    | (?:de\s+)?forma\s+(?:cont[ií]nua|direta),?\s* | (?:a\s+)?serem\s+executados\s*
    | material\s+(?:permanente|de\s+consumo)\s*[-–:]\s*
    | correspondentes?\s+a[oà]?s?\s+ | comuns\s+de\s+ | pelos\s+correios,\s+de\s+ | executar\s+
    | (?:as?\s+)?atividades?\s+de\s+ | por\s+dispensa\s+de\s+licita[cç][aã]o,\s* | direta\s+de\s+
    | no\s+regime\s+de\s+empreitada\s+por\s+pre[cç]o\s+unit[aá]rio\s* | presente\s+instrumento,?\s*
    | em\s+sistema\s+de\s+registro\s+de\s+pre[cç]os\s+(?:de\s+)?
    | (?:item|lote)\s+\d+\s*[:\-–]\s* | \(s\)\s* | ,\s* | \d+\s*\([^)]{3,40}\)\s*
    )"""
)


@lru_cache(maxsize=1)
def _frequencia():
    from wordfreq import get_frequency_dict

    return get_frequency_dict("pt", wordlist="best")


class Acentos:
    """Muitos extratos foram publicados sem acento. Repõe só no título, pela forma mais comum."""

    def __init__(self, textos: list[str]):
        c: Counter[str] = Counter()
        for t in textos:
            c.update(p for p in re.findall(r"[a-zà-ú]+", t.lower()))
        formas: dict[str, Counter[str]] = defaultdict(Counter)
        try:
            for p, f in _frequencia().items():
                if p.isalpha() and len(p) > 3:
                    formas[sem_acento(p)][p] += f * 1e7
        except ImportError:
            pass
        for p, n in c.items():
            if p != sem_acento(p):
                formas[sem_acento(p)][p] += n * 20
        self.mapa = {k: v.most_common(1)[0][0] for k, v in formas.items()}

    def repor(self, t: str) -> str:
        if t != sem_acento(t):
            return t

        def troca(m: re.Match[str]) -> str:
            p = m[0]
            if len(p) < 4:
                return p
            q = self.mapa.get(p.lower(), p)
            return q.upper() if p.isupper() else q.capitalize() if p[0].isupper() else q

        return re.sub(r"[A-Za-z]+", troca, t)


_GENERICO = re.compile(
    r"(?i)^(?:servi[cç]os?|t[eé]cnicos?|especializad[oa]s?|contrata[cç][aã]o|quantidade(?:\s+\d+\s*\([^)]*\))?|continuados|"
    r"presente contrato emergencial|materia(?:l|is) permanentes?|execu[cç][aã]o de obra|sele[cç][aã]o de empresa|"
    r"monitor tipo|servi[cç]o direto|profissionais especializados|sistema de registro de pre[cç]os|o brb|de)$"
)

SIGLAS = frozenset(
    "df inas gdf brb led gps tic cftv uti cpd rg gnv pmdf cbmdf dna tv dj slu mei ti crm sql nvr dvr "
    "caesb ceb novacap der detran ses see ssp sus epi dodf usb ssd hd pc ra eta ete vrf ppci spda "
    "seagri sedes codhab iprev emater ceasa adasa ibram fapdf fepecs creas cras suse vmware srp bgs seec".split()
)


def fazer_titulo(objeto: str, ac: Acentos, limite: int = 62) -> str:
    t = re.sub(r"(?i)\bser vi[cç]os", lambda m: m[0].replace(" ", ""), juntar_linhas(objeto))
    t = re.sub(r"^[\W_]+", "", t)
    t = re.sub(r"(?i)\bcredeciamento\b", "Credenciamento", t)
    for _ in range(9):
        novo = _ENROLACAO.sub("", t, count=1)
        if novo == t or len(novo) < 9:
            break
        t = novo
    inteiro = t
    t = re.split(
        r"(?i)[;:]|\s[-–]\s|, (?:conforme|consoante|para (?:atender|suprir)|visando|a fim|de acordo|sob |com vistas|incluindo|inclusive|"
        r"nos termos|compreendendo|no [aâ]mbito|por meio|pertencentes|necess[aá]ri|destinad)|"
        r" (?:conforme|consoante|visando|a fim de|de acordo com|com vistas|para atender|com a finalidade|objetivando) ",
        t,
    )[0].strip(" ,.-–(") or t
    if _GENERICO.match(t):
        t = re.sub(r"(?i)^" + re.escape(t) + r"[\s;:,\-–]*(?:de |para |na |em )?", "", inteiro) or t
    t = re.sub(r"^(?:[eE]|[oO]s?|[aA]s?)\s+", "", t)
    t = ac.repor(t)
    letras = [c for c in t if c.isalpha()]
    if letras and sum(c.isupper() for c in letras) / len(letras) > 0.5:
        t = " ".join(p if sem_acento(p).lower().strip("(),.") in SIGLAS or re.search(r"\d", p) else p.lower()
                     for p in t.split())
        if sem_acento(t) == t:
            t = ac.repor(t)
        t = re.sub(r"(?i)\b(inas|gdf|df|brb|led)\b", lambda m: m[0].upper(), t)
    return encurtar(t[:1].upper() + t[1:], limite)


def encurtar(t: str, limite: int = 62) -> str:
    if len(t) <= limite:
        return t
    corte = t[:limite].rsplit(" ", 1)[0]
    corte = re.sub(r"(?:\s+(?:de|da|do|das|dos|e|em|para|a|o|as|os|com|no|na|nos|nas|por|ao|à|\(\w*))+$", "", corte)
    return corte.rstrip(" ,.;:-–(") + "…"


_EMPRESAS = [
    re.compile(p)
    for p in (
        r"(?i)contratante,?\s+(?:e\s+(?:a\s+(?:empresa\s+)?)?)?(.{3,90}?),?\s+na\s+qualidade\s+de\s+contratad",
        r"(?i)contratad[ao]\s*:\s*(.{3,90}?)(?:,?\s*(?:inscrit|cnpj|\bCPF)|\.\s|;|\s[-–]\s(?:cnpj|esp[eé]cie))",
        r"(?i)\be?\s*a\s+empresa\s*:?\s+(.{3,90}?)(?:,?\s*(?:inscrit|cnpj|na\s+qualidade|\(contrat|\(cnpj)|\.\s*(?:d[oe]\s+)?(?:obj|proc|fund)|[;:]|, )",
        r"(?i)partes\s*:.{3,140}?\s(?:e|x)\s+(?:a\s+)?(?:empresa\s+)?([^.;:]{3,90}?(?:ltda|eireli|s[./]?a\b|\bme\b|epp|s/s)[^.;:,]{0,8})",
        r"(?i)(?:partes|contratantes)\s*:.{3,170}?(?:\s+x|\s+e|,\s*e)\s+(?:[oa]\s+)?(?:empresa\s+)?((?:(?!\se\s|\sx\s).|\se\s(?=(?:servi|com|ind|da\s|do\s|comerc|constr|produ)))[^.;:]{3,90}?)(?:\.|;|,|\s-\s|:)\s*(?:esp[eé]cie|da\s+modal|d?[oa]?\s*obj|fund|proc|dispensa|o\s+presente|cnpj)",
        r"(?i)(?:fornecedor[a]?|cedente|locador[a]?)\s*:\s*([^.;]{3,80}?)[.;]",
        r"(?i)patrocinio\s+junto\s+[aà]?o?\s+(.{3,80}?),",
        r"(?i)celebrado\s+junto\s+[aà]\s+(.{3,70}?),",
    )
]


def achar_empresa(t: str) -> str:
    for p in _EMPRESAS:
        m = p.search(t)
        if m and "[" not in m[1] and "pessoa física" not in m[1] and not re.search(r"(?i)objeto|processo|contrato|R\$|valor", m[1]):
            n = re.split(r"(?i)distrito federal\s+x\s+|cidadania\s+x\s+|^x\s+|^[oa]\s+", m[1])[-1]
            return re.sub(r"\s*[-–]?\s*(?:\bEPP|\bME|\bEIRELI|\bLTDA\.?|\bS[./]?A\.?)+(?:[\s/\-–]*(?:ME|EPP))?\s*$", "",
                          n.strip(" ,.-–"), flags=re.I).strip(" ,.-–")
    return ""


def nome_proprio(n: str) -> str:
    if sum(c.isupper() for c in n) < 0.6 * max(1, sum(c.isalpha() for c in n)):
        return n
    return " ".join(
        p if len(p) <= 2 and p.lower() not in ("de", "da", "do", "e") or not re.search(r"[AEIOUÁÉÍÓÚÃÕÂÊÔ]", p)
        else p.lower() if p.lower() in ("de", "da", "do", "das", "dos", "e", "em") else p.capitalize()
        for p in n.split()
    )


def chave(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", sem_acento(t).lower()).strip()


def preparar(linhas_a: list[dict], linhas_b: list[dict]) -> tuple[list[dict], list[dict], dict]:
    grupos: dict[tuple[str, str], dict] = {}
    for base, linhas in (("A", linhas_a), ("B", linhas_b)):
        for o in linhas:
            g = grupos.setdefault((o["pdf"], o["extrato"]), {"A": [], "B": [], "o": o})
            g[base].append(o["pergunta"])
            if "objeto" in o:
                g["o"] = o
    brutos = []
    nomes: set[str] = set()
    conta: Counter[str] = Counter()
    for (pdf, extrato), g in grupos.items():
        junto = juntar_linhas(extrato)
        daqui = pessoas_contratadas(junto)
        texto = limpar_cpf(junto)
        # Em 5 concessões de terra a resposta do conjunto é a área em hectares, não dinheiro.
        r = g["o"]["resposta"].replace("R$", "").strip()
        if re.search(rf"com area de {re.escape(r)}\d*\s*hectares", sem_acento(texto)):
            conta["sem_valor_em_reais"] += 1
            continue
        texto, cortes = cortar_pessoas(texto)
        texto, soltos = tirar_cargo_solto(texto)
        texto = re.sub(r"\s*\b(?:dos\s+)?(?:assinantes|signat[aá]rios)\s*:?\s*$", "", texto, flags=re.I)
        daqui |= {sem_acento(n).lower() for n in soltos} | nomes_de_pessoa(cortes)
        nomes |= daqui
        conta["trechos_de_pessoas_retirados"] += len(cortes) + len(soltos)
        brutos.append((pdf, daqui, donos_de_firma(junto), texto, g))
    conta["nomes_distintos"] = len(nomes)
    ac = Acentos([b[3] for b in brutos])
    docs, perguntas = [], []
    for i, (pdf, daqui, donos, texto, g) in enumerate(brutos):
        texto, k = ocultar_nomes(texto, nomes)
        conta["nomes_ocultos_no_texto"] += k
        objeto, _ = cortar_pessoas(limpar_cpf(juntar_linhas(g["o"]["objeto"])))
        objeto, _ = ocultar_nomes(tirar_cargo_solto(objeto)[0], nomes)
        objeto = objeto.strip(" .,;-–")
        grupo = "ajuste" if pdf in PDFS_AJUSTE else "prova"
        docs.append({
            "id": f"dodf-{i:03d}", "titulo": fazer_titulo(objeto, ac), "objeto": objeto, "texto": texto,
            "valor": para_numero(g["o"]["resposta"]), "onde": onde_esta(texto, g["o"]["resposta"]), "orgao": achar_orgao(texto), "empresa": nome_proprio(achar_empresa(texto)),
            "ano": achar_ano(texto, pdf), "pdf": pdf.replace(" INTEGRA.pdf", ""), "grupo": grupo,
        })
        alvo = re.sub(r"\D", "", g["o"]["resposta"])
        for base in "AB":
            for v, q in enumerate(g[base]):
                q = limpar_cpf(re.sub(r"\s+", " ", q).strip())
                if any(re.sub(r"\D", "", n) == alvo for n in re.findall(r"\d[\d.,]{3,}\d", q)):
                    conta[f"perguntas_{base}_com_a_resposta_dentro"] += 1
                    continue
                q, k = ocultar_nomes(q, nomes)
                q, j = ocultar_parecidos(q, daqui | donos)
                conta["nomes_ocultos_em_perguntas"] += k + j
                perguntas.append({"q": q, "i": i, "base": base, "v": v, "grupo": grupo})
    # Mesmo objeto e mesmo valor: nenhuma busca consegue separar, e a resposta certa é igual.
    gemeos: dict[tuple[str, float], list[int]] = defaultdict(list)
    for i, d in enumerate(docs):
        gemeos[(chave(d["objeto"]), d["valor"])].append(i)
    for ids in gemeos.values():
        for i in ids:
            docs[i]["gemeo"] = ids[0]
    for d in docs:
        d["tema"] = achar_tema(d["titulo"], d["objeto"], d["texto"])
    conta["extratos_com_gemeo"] = sum(len(v) for v in gemeos.values() if len(v) > 1)
    iguais = Counter(chave(d["objeto"]) for d in docs)
    titulos = Counter(d["titulo"] for d in docs)
    for d in docs:
        if "AOS BENEFICIÁRIOS DO PLANO DE ASSIST" in d["objeto"].upper():
            d["titulo"] = encurtar("Plano GDF Saúde: " + (d["empresa"] or "credenciamento"))
        elif titulos[d["titulo"]] > 1 and d["empresa"]:
            d["titulo"] = encurtar(encurtar(d["titulo"].rstrip("…"), 36).rstrip("…") + ": " + d["empresa"])
    conta["extratos_com_objeto_repetido"] = sum(n for n in iguais.values() if n > 1)
    conta["extratos"] = len(docs)
    return docs, perguntas, dict(conta)


def ler(p: str | Path) -> list[dict]:
    return [json.loads(x) for x in Path(p).read_text(encoding="utf-8").split("\n") if x.strip()]


def gravar(p: Path, linhas: list[dict]) -> None:
    p.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in linhas), encoding="utf-8")


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--a", required=True)
    a.add_argument("--b", required=True)
    a.add_argument("--saida", default="dados")
    x = a.parse_args()
    docs, perguntas, conta = preparar(ler(x.a), ler(x.b))
    s = Path(x.saida)
    gravar(s / "extratos.jsonl", docs)
    gravar(s / "perguntas.jsonl", perguntas)
    print(json.dumps(conta, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
