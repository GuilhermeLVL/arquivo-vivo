"""Limpeza dos extratos: junta linhas do PDF e tira nomes de pessoas.

O texto do Diário Oficial cita quem assinou, quem fiscaliza e quem executa o contrato.
Nada disso ajuda a achar o valor, então sai antes de indexar e antes de publicar.
Empresa e órgão ficam.
"""

from __future__ import annotations

import re
import unicodedata

NOME_OCULTO = "[nome retirado]"

_MAI = "A-ZÁÀÂÃÉÊÍÓÔÕÚÜÇ"
_MIN = "a-záàâãéêíóôõúüçñ"
_PAL = rf"(?:[{_MAI}][{_MAI}{_MIN}'’.]+|[{_MAI}]\.?)"
_LIG = r"(?:d[aeo]s?|e|D[AEO]S?|E)"
NOME = rf"{_PAL}(?:\s+(?:{_LIG}\s+)?{_PAL}){{1,7}}"

_NOME_SEM_E = rf"{_PAL}(?:\s+(?:(?:d[aeo]s?|D[AEO]S?)\s+)?{_PAL}){{1,7}}"  # "Park Way e Fulana": dois nomes, não um

# Onde começa um trecho que fala de pessoas.
_COMECO = re.compile(
    r"""(?ix)
    (?: (?:d[oa]s?\s+)?signat[aá]ri[oa]s?\b
      | \bassinantes?\b(?=\s*[:\-–])
      | \bassinaturas?\s*:(?=\s*(?:p/|pel[ao]s?\b))
      | \bassinam\b
      | \bassinou\b | \bassinaram\b
      | \bassinad[oa]\s+por\b
      | \b(?:gestor(?:a|es)?|executor(?:a|es)?|fisca(?:l|is)|suplentes?|testemunhas?)
          (?:\s+(?:titular|suplente|substitut[oa]|t[eé]cnic[oa]|administrativ[oa]|d[oe]\s+(?:contrato|ajuste|presente\s+contrato)))*\s*[:\-–]
      | \btestemunhas?\b
      | (?-i:\bFISCALIZA[CÇ][AÃ]O\s*:)
      | (?-i:\bFISCALIZA[CÇ][AÃ]O\b)(?=[^.]{3,60}?[.,\s]\s*(?:para\s+)?(?:gestor|fisca|como\s+rep)|\s*(?-i:[A-Z][a-z]+\s+[A-Z]))
      | \bp/\s*contrata\s*n\s*t\s*e\s*:
      | \bp/\s*(?:[a-zà-ú\-]+(?:\s+e\s+p/\s*\w+)?)\s*[:\-–]
      | \b(?:das\s+)?partes\s*:\s*(?=pel[ao]\s+contrat\w+\s*,)
      | \bpel[ao]s?\s+(?:[^:;.]|\.(?=[A-Z\s]{0,3}[A-Z]\.)|(?<=\bS)\.){2,110}:
      | \brepresentad[oa]s?\s+(?:neste\s+ato\s+)?(?:por|pel[ao])\b(?![^;]{0,60}cnpj)
      | \bneste\s+ato\s+representad
    )"""
)

# Rótulos que encerram o trecho de pessoas, porque voltam a falar do contrato.
_ROTULO = re.compile(
    r"""(?ix)
    (?:^|(?<=[.;,)\-–\s]))
    (?: (?:n[uú]mero\s+do\s+)?processo\b(?!\s+administrativo\s+disciplinar)
      | (?:d[oae]\s+|prazo\s+(?:de|da)\s+)?vig[eê]ncia\s*[:\-–]
      | (?:d[oe]\s+)?valor(?:\s+(?:total|global|mensal|estimado|anual|d[oe]\s+contrato))*\s*[:\-–]
      | (?:d[oe]\s+)?objeto(?:\s+d[oe]\s+contrato)?\s*[:\-–]
      | data\s+(?:d[ae]\s+)?(?:assinatura|celebra[cç][aã]o)\b
      | (?:da\s+)?assinatura(?:\s+do\s+contrato)?\s*:\s*(?=\d)
      | licita[cç][aã]o\s*[:\-–] | modalidade\b
      | (?:da\s+)?dota[cç][aã]o\b | as\s+despesas\b | nota\s+de\s+empenho\b
      | (?:d[oe]\s+)?fundament\w+(?:\s+legal)?\s*[:\-–] | embasamento\s+legal
      | fonte\s+de\s+recurso | natureza\s+d[ae]\s+despesa | programa\s+de\s+trabalho
      | (?:d[oe]\s+)?prazo\b | (?:dos\s+)?recursos\b
      | \(\*\)\s*republicad | contratad[ao]\s*:(?=\s*[^:]{3,90}cnpj)
      | esp[eé]cie\s*: | partes\s*:
    )"""
)

_CPF = re.compile(
    r"(?i)(?:,?\s*(?:inscrit[oa]\s+no\s+|portador[a]?\s+do\s+)?CPF(?:/MF)?\s*(?:sob\s+o\s+)?"
    r"(?:n[ºo°.]*\s*)?:?\s*)?\b(?:\d{3}|[\*xX]{3})\.?(?:\d{3}|[\*xX]{3})\.(?:\d{3}|[\*xX]{3})\s*-\s*(?:\d{2}|[\*xX]{2})\b"
)
_MATRICULA = re.compile(r"(?i),?\s*matr[ií]cula\s*(?:n[ºo°.]*\s*)?:?\s*[\d.\-/xX]+")


def sem_acento(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def juntar_linhas(t: str) -> str:
    t = t.replace("\u00ad", "").replace("\u00a0", " ")
    t = re.sub(r"(?<=[a-zà-ú])-\s*\n\s*(?=[a-zà-ú])", "", t)
    t = re.sub(r"[\u2000-\u200f\u2028\u2029\ufeff]", " ", t)
    t = re.sub(r"_{3,}", " ", t)
    t = re.sub(r"\s+", " ", t)

    # "DES E N V O LV I M E N TO": o PDF espalhou as letras da palavra
    def cola(m: re.Match[str]) -> str:
        return m[0].replace(" ", "")

    t = re.sub(r"\b(?:[A-ZÇÃÕÁÉÍÓÚÂÊÔ]{1,3} ){4,}[A-ZÇÃÕÁÉÍÓÚÂÊÔ]{1,3}\b", cola, t)
    return t.strip()


def cortar_pessoas(t: str) -> tuple[str, list[str]]:
    """Tira os trechos de assinatura, gestão e fiscalização. Devolve também o que saiu."""
    fora: list[str] = []
    feito: list[str] = []
    resto = t
    while True:
        m = _COMECO.search(resto)
        if not m:
            feito.append(resto)
            break
        fim = _ROTULO.search(resto, m.end())
        ate = fim.start() if fim else len(resto)
        feito.append(resto[: m.start()].rstrip(" ,;-–"))
        fora.append(resto[m.start() : ate])
        resto = " " + resto[ate:]
        if not fim:
            break
    limpo = re.sub(r"\s+", " ", " ".join(p for p in feito if p.strip())).strip()
    return limpo, fora


_CARGO = (
    r"(?:Gerente|Chefe|Presidente|Superintendente|Diretora?|Secret[aá]ri[oa]|Subsecret[aá]ri[oa]|"
    r"Coordenadora?|Administradora?|S[oó]ci[oa]|Representante|Ordenadora?|Assessora?|Procuradora?|"
    r"Pregoeir[oa]|Propriet[aá]ri[oa]|Comandante|Executora?|Gestora?|Titular)"
)
_NOME_CARGO = re.compile(
    rf"(?:[Dd]as [Pp]artes: )?(?P<n>{NOME})\s*[,.\-–]\s*(?:na qualidade de )?{_CARGO}\b"
    rf"(?:[ \-–/]?[\w\-–/]+){{0,6}}?(?=\s*[.;,]|\s+e\s+[{_MAI}]|$)"
)
_EMPRESA = re.compile(
    r"(?i)\b(ltda|me|epp|eireli|(?<!de )s[./]?a\.?|cia|cooperativa|associa\w+|instituto|com[eé]rcio|servi[cç]os|"
    r"companhia|secretaria|distrito|administra[cç][aã]o|contrat\w+|banco|empresa|funda[cç][aã]o|governo|"
    r"departamento|brasil|federal|regional|estado|hospital|cl[ií]nica|cons[oó]rcio|constru\w+|"
    r"distribui\w+|engenharia|diretoria?|presidente|legal|executiv\w+|t[eé]cnic\w+|comercial|lei|"
    r"decreto|nota|empenho|vig[eê]ncia|contrato|processo|energ\w+|bras[ií]lia|s[oó]ci[oa]|gerente|"
    r"secret[aá]ri[oa]|superintendente|administrador\w*|representante\w*|signat\w+|gestor\w*|"
    r"executor\w*|fiscal\w*|assinantes?|data|valor|pel[ao]|matr\w+|social|desenvolvimento|sa[uú]de|"
    r"tabela|sus|p[uú]blic\w+|unidade|ci[eê]ncia|casa|militar|lago|sul|norte|plano|piloto|samambaia|caixa|"
    r"servi[cç]o|tecnologia|informa\w+|comunica\w+|cl[ií]nica|oftalm\w+|econ[oô]mica|qualidade|regulamento|n[uú]cleo|rural|programas?|trabalho|consumo|materia\w+|carteira|identidade|way|sociedade|individual|"
    r"reformas|digital|brinquedos|commerce|obras|or[cç]amento|gest[aã]o|aquisi\w+|comiss\w+|sistema\w*)\b"
)


def tirar_cargo_solto(t: str) -> tuple[str, set[str]]:
    """"FULANO DE TAL - Gerente de Área" no fim do extrato, sem rótulo antes."""
    nomes: set[str] = set()

    def troca(m: re.Match[str]) -> str:
        if _EMPRESA.search(m["n"]):
            return m[0]
        nomes.add(m["n"])
        return ""

    return re.sub(r"\s+", " ", _NOME_CARGO.sub(troca, t)).strip(), nomes


def nomes_de_pessoa(trechos: list[str]) -> set[str]:
    """Nomes com duas palavras ou mais vistos nos trechos de assinatura, para caçar no resto."""
    achados: set[str] = set()
    for tr in trechos:
        # "Dias Júnior. Pelo BRB": o ponto final separa, a inicial "C." não
        pedacos = re.split(r"(?<=[a-zà-úA-ZÀ-Ú]{3})\.\s|[:;,]|\s[-–]\s|\se\s(?=[A-ZÀ-Ú])|\sE\s(?=[A-ZÀ-Ú])", tr)
        for n in (n for x in [tr, *pedacos] for n in re.findall(NOME, x)):
            n = re.sub(r"^[Xx]\s+", "", re.sub(r"\s+", " ", n).strip(" ."))
            if len([p for p in n.split() if len(p) > 2]) >= 2 and not _EMPRESA.search(n):
                achados.add(sem_acento(n).lower())
    return achados


# "Edite Araujo e Silva ME", "Magalhães de Gouveia - Sociedade Individual": é o nome da firma, fica
_E_FIRMA = re.compile(
    r"(?i)(?:\s+(?:e\s+|d[aeo]s?\s+)?\w+)?[\s,\-–]*"
    r"(?:me\b|epp\b|eireli|ltda|s/?a\b|com[eé]rcio|servi[cç]|sociedade|extintores|distribuidora)"
)


def ocultar_nomes(t: str, nomes: set[str]) -> tuple[str, int]:
    """Tira do texto qualquer nome já visto em assinatura, menos quando é nome de empresa."""
    plano = sem_acento(t).lower()
    if len(plano) != len(t):
        plano = t.lower()
    cortes: list[tuple[int, int]] = []
    for n in sorted(nomes, key=len, reverse=True):
        if n not in plano:
            continue
        for m in re.finditer(rf"\b{re.escape(n)}\b", plano):
            depois = plano[m.end() : m.end() + 40]
            if _E_FIRMA.match(depois):
                continue
            if not any(a <= m.start() < b for a, b in cortes):
                cortes.append((m.start(), m.end()))
    for a, b in sorted(cortes, reverse=True):
        t = t[:a] + NOME_OCULTO + t[b:]
    t = re.sub(rf"(?:{re.escape(NOME_OCULTO)}[^\]\[]{{0,2}})+{re.escape(NOME_OCULTO)}\S*", NOME_OCULTO, t)
    return t, len(cortes)


def _proximas(a: str, b: str) -> bool:
    """Mesma palavra, com tolerância a uma letra trocada ou repetida."""
    if a == b:
        return True
    if min(len(a), len(b)) < 5 or abs(len(a) - len(b)) > 1:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    return a[i + 1 :] == b[i + 1 :] or a[i + 1 :] == b[i:] or a[i:] == b[i + 1 :]


def ocultar_parecidos(pergunta: str, nomes_do_extrato: set[str]) -> tuple[str, int]:
    """As perguntas repetem nomes do extrato com erro de grafia. Duas palavras iguais ao nome já bastam."""
    k = 0

    def troca(m: re.Match[str]) -> str:
        nonlocal k
        ps = [p for p in re.findall(r"[a-z]+", sem_acento(m[0]).lower()) if len(p) > 2]
        resto = pergunta[m.end() : m.end() + 40]
        if _EMPRESA.search(m[0]) or _E_FIRMA.match(resto):
            return m[0]
        for n in nomes_do_extrato:
            alvo = [p for p in n.split() if len(p) > 2]
            if sum(any(_proximas(p, a) for a in alvo) for p in ps) >= 2:
                k += 1
                return NOME_OCULTO
        return m[0]

    return re.sub(_NOME_SEM_E, troca, pergunta), k

_COM_CPF = re.compile(rf"(?P<n>{NOME})(\s*,[^.;:]{{0,80}}?)?(?=,?\s*(?:inscrit[oa]\s+no\s+)?CPF)")
_CONTRATADO = re.compile(rf"(?P<n>{NOME})(?=\s+na qualidade de Contratado\b)")
# Contratado sem nenhum sinal de firma ("X FULANO DE TAL. OBJETO"): trato como pessoa.
_SEM_FIRMA = re.compile(
    rf"(?:(?<=CONTRATANTE, )|(?<=CIDADANIA X ))(?P<n>{NOME})(?=\s+na qualidade de CONTRATADA\b|\.\s+OBJETO\b)"
)
# Firma individual: no extrato fica, porque tem CNPJ. Na pergunta, sem o "ME", vira só o nome da pessoa.
_FIRMA_COM_NOME = re.compile(rf"(?P<n>{NOME})(?=\s*[-–]?\s*(?:ME|EPP)\b)")
_PILOTO = re.compile(rf"(?i:(?<=piloto ))(?P<n>{_PAL}\s+{_PAL})")
_LOCADOR = re.compile(rf"(?<=Locador: )(?P<n>{NOME}(?:\s+e\s+{NOME})*)(?=\.)")


_RAMO = re.compile(
    r"(?i)\b(?:ltda|eireli|me|epp|mei|ss|s[./]a|s/s|ind[uú]str|com[eé]rc|tecnol|t[eé]cnic|solu[cç]|sistem|engenh|constru|distrib|"
    r"servi[cç]|coop|associa|institu|cl[ií]nic|hosp|laborat|fisio|centro|funda[cç]|empres|banco|cons[oó]r|consult|grupo|m[eé]dic|medicina|"
    r"sa[uú]de|corpora|produ[tc]|import|represent|gr[aá]fic|edit|materia|equip|federa|sindic|transport|turis|locad|seguran|vigil|m[oó]vei|"
    r"odont|psico|oncol|derma|oftal|diagn|nutri|cardio|radio|oto|reab|imag|anest|neuro|ortop|pediat|gastro|uro|an[aá]lis|anat|soc|office)"
)


def _e_firma(n: str) -> bool:
    return bool(_RAMO.search(n) or _EMPRESA.search(n))


def donos_de_firma(t: str) -> set[str]:
    """Nome de pessoa usado como nome de firma individual. Serve só para limpar as perguntas."""
    return {sem_acento(m["n"]).lower() for m in _FIRMA_COM_NOME.finditer(t) if not _e_firma(m["n"])}


def pessoas_contratadas(t: str) -> set[str]:
    """Nome de quem foi contratado como pessoa física. Sai do texto em limpar_cpf."""
    nomes = {m["n"] for p in (_COM_CPF, _CONTRATADO, _LOCADOR, _SEM_FIRMA, _PILOTO) for m in p.finditer(t)
             if not (_e_firma(m["n"]) if p is _SEM_FIRMA else _EMPRESA.search(m["n"]))}
    return {x for n in nomes for x in nomes_de_pessoa([n])}


def limpar_cpf(t: str) -> str:
    t = _COM_CPF.sub("pessoa física", t)
    t = _CONTRATADO.sub("pessoa física", t)
    t = _SEM_FIRMA.sub(lambda m: m[0] if _e_firma(m["n"]) else NOME_OCULTO, t)
    t = _PILOTO.sub(NOME_OCULTO, t)
    t = re.sub(rf"(?<=EPP: ){NOME}(?=\.)", NOME_OCULTO, t)
    t = re.sub(rf"({NOME})\s+\d{{11}}\b(?:\s*-\s*(?:MEI|ME))?", _sem_mei, t)
    return _MATRICULA.sub("", _CPF.sub("", t))


def _sem_mei(m: re.Match[str]) -> str:
    """O nome de empresa do MEI é o nome da pessoa seguido do CPF."""
    return m[0] if re.search(r"(?i)anvisa|cnpj|nacional", m[0]) else "microempreendedor individual"
