"""Temas do mapa. Os grupos vieram de um agrupamento dos vetores; os nomes e as palavras-chave, da leitura."""

from __future__ import annotations

import re

from .limpeza import sem_acento

TEMAS: list[tuple[str, str]] = [
    ("Plano de saúde dos servidores", r"beneficiarios do plano de assist"),
    ("Banco, arrecadação e aluguel", r"correspondente no pais|bancari|arrecadac|entidade financeira|(?:locacao|aluguel) de imove|imovel rural|financiamento|"
     r"serviços?, de forma direta, do banco|pagamento do .programa|subemprestimo|contrato de rateio|lt 225|consignac|econsig"),
    ("Eventos, cultura e esporte", r"evento|corrida|passagens aereas|outdoor|patrocini|projeto \W?\w*.{0,40}(?:festival|desafio|stand up|premio|feiras|inspira|stock|acustico)|congresso|"
     r"espetaculo|cronometrage|concurso v premio|aniversario|campeonato|festival|analise tecnica|publico infantil|onibus executivo|"
     r"locacao de tendas|agenciamento de viage|agente de viage|desafio nacional|museolog|artistic|debandando|piloto lucas|servidores comissionados e convidados"),
    ("Comida e água", r"alimentac(?:ao|oes)(?! de)|refeic|generos? aliment|agua mineral|hortifrut|frutas|lanche|agricultura familiar|restaurante|nutricao parenteral|cozinha|preparo, fornec|cestas de|genero alimenticio|copeir"),
    ("Clínicas e atendimento médico", r"fisioterap|oftalmo|radiolog|dermatolog|otorrino|gastro|internac|home care|domiciliar|psiquiatr|psicoativ|cirurg(?:ia|ica de)|"
     r"odontologicos por imagem|assistencia a saude|terapia|clinic|hospitala|diagnosticos? ou terap|saude mental|coloproct|emergenciais em saude"),
    ("Equipamento e material de saúde", r"equipamentos? de (?:saude|enfermagem)|ortese|protese|glicemia|ultrasson|tomograf|estufa digital|hemato|reagente|contagem automatica|"
     r"medicament|hospitalar|qualificar os atendimentos|odontolog|diagnostic|dna|urnas mortuarias|fios? cirurg|insumos para realizacao|biomedic"),
    ("Veículos, máquinas e armas", r"veiculo|viatura|pneu|motociclet|caminhonet|camionet|helicopter|aeronave|drone|trator|grade aradora|rocadeira|retroescav|plaina|"
     r"empilhadeira|arma de fogo|armas de fogo|pistola|municao|lubrificant|mecanica|unidade movel|compostador|carreta|semeadora|tracao|munic|aradora|bicicleta|van com"),
    ("Energia, iluminação e saneamento", r"energia|iluminacao|eletric|transformador|para-?raios|isolador|conector|cabos de|alcas preform|emendas polim|elos fus|medidores|"
     r"barramento|ancoragem|gerador|subestac|esgoto|esgotamento|abastecimento de agua|alta tensao|luminaria|medicao de agua|tubo cera|polieletro|reservatorio|booster|saneamento|unidade consumidora|ceb 1|combustivel|gas natural"),
    ("Tecnologia e telefonia", r"software|informatica|tecnologia da informacao|computador|notebook|microcomput|servidores de rede|licenc|telefon|telecomunic|storage|fibra|gps|"
     r"pontos? de funcao|impressao|scanner|cftv|audio e video|certificacao digital|monitor|workstation|impressora|biometri|solucao tecnolog|solucao de|sustentacao|sistema integrado|microsoft|pbx|ust|projetor|caixas de som|pesquisas e comparacao|ensaios e cert"),
    ("Obras e reformas", r"\bobras?\b|reforma|construcao|engenharia|impermeabiliz|asfalt|pavimenta|arquitet|recuperacao das|quadras? poliesp|quadra na|divisoria|piso|telhado|telhas|meio fio|"
     r"parque infantil|parques infantis|modulos estruturais|brita|cimento|vidros|pelicula|calhas|toldo|ponte jk|juntas de dilatacao|coberturas|adaptacao de espacos|ponto de entrega|edificac|material de pintura|cameras? frigor|guia tipo"),
    ("Limpeza, segurança e manutenção", r"limpeza|vigilancia|seguranca armada|manutencao|conservacao|pragas|dedetiz|extintor|elevador|chaveiro|chaves|coleta|residuos|catadores|"
     r"sentenciados|preso|reparo|continuad|jardin|plantio|mudas|terceiriza|mao de obra|ar condicionado|recepcion"),
    ("Móveis, roupas e materiais", r"moveis|mobiliari|mesas?|sofa|armario|bebedouro|cama, mesa|uniforme|chuteira|botas|camiset|confecc|material|materiais|grafic|tendas|insumos|adubo|mamona|"
     r"jornais|periodic|sinalizacao|carimbo|bobina|protecao individual|coletes|brinquedo|cracha|cartoes|cartao|maquinas de costura|aquisicao de bens|tinta|doacao"),
    ("Estudos, cursos e consultoria", r"consultor|auditoria|curso|treinamento|capacitac|pesquisa|estudo|estagi|concurso|avaliacao|elaboracao|assessoria|juridic|ensino|autoescola|investigac|"
     r"indicador|coleta de dados|gestao|publicac|publicidade|correios|apoio institucional|ambiental|revisao"),
]
_TEMAS = [(n, re.compile(p)) for n, p in TEMAS]

# Do assunto mais específico para o mais geral: o primeiro que bate vence.
_ORDEM = [0, 2, 1, 3, 5, 4, 6, 8, 7, 9, 10, 12, 11]


def achar_tema(titulo: str, objeto: str, texto: str = "") -> int:
    """Primeiro o começo do título, que é o miolo do objeto. Depois o objeto. Depois o extrato inteiro."""
    if _TEMAS[0][1].search(sem_acento(objeto).lower()):
        return 0
    for alvo in (titulo.split(": ")[0], objeto[:260], objeto, texto):
        a = sem_acento(alvo).lower()
        for k in _ORDEM:
            if _TEMAS[k][1].search(a):
                return k
    return len(TEMAS) - 1
