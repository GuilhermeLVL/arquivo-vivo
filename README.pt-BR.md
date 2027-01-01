# Arquivo Vivo

**Pergunte quanto custou um contrato público e compare quatro buscas: qual acha, qual se perde e qual recusa.**

[English](README.md) · Português · [Español](README.es.md)

![Quatro linhas saem de uma pergunta sobre controle de pombos e chegam a folhas de contrato agrupadas por assunto. Três chegam na certa. Um cartão mostra o valor e o trecho destacado](docs/screen.webp)

**[Abra no navegador](https://full-stack-ai-portfolio.vercel.app/projects?p=arquivo)** (tela em português, inglês, espanhol e chinês; os contratos estão em português)

## O problema

Quem monta um sistema que responde a partir de documentos precisa escolher a busca: por palavra, por significado ou as duas. Muitas vezes a escolha é por moda. E quando o documento não existe, muitos sistemas respondem mesmo assim.

Este projeto mede essa escolha em contratos reais do Distrito Federal, com 3.245 perguntas.

## Como funciona

1. Nomes de pessoas, assinaturas e CPF saem dos contratos antes de qualquer indexação.
2. **Palavra:** BM25 com acento, plural e número tratados para o português.
3. **Significado:** os vetores dos contratos vêm do multilingual-e5-small. O da pergunta vem de uma tabela de 2 MB com 16 mil palavras, treinada para imitar o modelo, que inteiro pesa 118 MB.
4. **Híbrida:** uma soma calibrada das duas.
5. **Reordenada:** os 30 primeiros da híbrida recebem 14 sinais simples, como "os números batem?", e um peso aprendido para cada um.
6. Cada busca decide se responde ou recusa. A resposta traz o valor e o trecho.

Nenhum modelo de linguagem responde aqui. O mesmo motor roda em Python e no navegador.

## Arquitetura

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/architecture.pt-BR-dark.svg">
  <img alt="A pergunta passa por uma busca por palavra e uma por significado em 549 contratos. Uma soma calibrada escolhe 30 candidatos e um reordenador pequeno e treinado decide a ordem. A recusa só deixa a resposta sair quando o contrato cobre a pergunta. A pessoa recebe o valor e o trecho que o prova." src="docs/readme/architecture.pt-BR.svg">
</picture>

## O que a prova mostra

- **A busca por palavra é difícil de vencer.** A híbrida não venceu. A reordenada venceu por pouco mais de 2 pontos.
- **O significado sozinho falha quando a pergunta tem nome ou número:** 55% contra 95%.
- **O significado sozinho quase nunca sabe recusar.** Sempre existe um vizinho mais próximo.
- **Mas ele acha o que as palavras perdem.** "Conserto de elevador" encontra um contrato que diz "manutenção".

## Decisões de projeto

| Decisão | Por quê | O que custa |
| --- | --- | --- |
| Uma tabela pequena no lugar do E5 inteiro no navegador | A página baixa 2 MB, e não 118 MB | O 1º lugar cai de 65,3% para 58,4% pelo assunto, e de 72,8% para 55,2% com nome ou número |
| Reordenador linear com 14 sinais legíveis | Dá para ler cada peso, e árvores de decisão foram um pouco piores | Ele só aprende o que os sinais medem |
| Soma calibrada no lugar de fusão por posição (RRF) | No ajuste, com o E5 inteiro, a RRF levou as perguntas com número de 96% para 83% | Mais um peso para ajustar |
| A recusa olha as palavras raras da pergunta | A nota do vetor quase não separa certo de errado | Três das quatro buscas recusam sinônimo |
| Nomes de pessoas retirados, também das perguntas | Ninguém precisa deles para achar um valor | Algumas perguntas perderam a única pista |
| Vetores em memória, Postgres opcional | 549 contratos cabem em 70 KB | Nada foi medido em grande escala |

## Padrões usados no código

| Padrão | Onde |
| :-- | :-- |
| O mesmo motor em duas linguagens, conferido por teste | [`arquivo/motor.py`](arquivo/motor.py), [`navegador/motor.js`](navegador/motor.js), [`testes/test_paridade.py`](testes/test_paridade.py) |
| Busca larga, depois reordena poucos | [`arquivo/reordenar.py`](arquivo/reordenar.py) (`sinais`) |
| Modelo pequeno que imita um grande (destilação) | [`treino/aprender.py`](treino/aprender.py) |
| Recusa abaixo de um limiar, um por busca | `SINAIS_RECUSA`, [`treino/recusa.py`](treino/recusa.py) |
| Armazém de vetores atrás de uma interface | [`arquivo/armazem.py`](arquivo/armazem.py) (`EmMemoria`, `PgVector`) |
| O teste falha quando o acerto cai | [`arquivo/avaliar.py`](arquivo/avaliar.py) (`travar`) |
| Ajuste e prova separados por arquivo de origem | `PDFS_AJUSTE` |
| Log estruturado, sem o texto da pergunta | [`arquivo/telemetria.py`](arquivo/telemetria.py) |


## Como foi testado

Os contratos vêm de 58 edições do Diário Oficial. Os 298 de 36 edições serviram para o ajuste. Os 251 das outras 22 são a prova. "Certo" é o contrato da pergunta, ou outro com o mesmo objeto e o mesmo valor. Entre parênteses, o intervalo de 95%, sorteando contratos e não perguntas.

**1º lugar, na prova**

| Busca | Pelo assunto (753 perguntas) | Com nome ou número (734) |
| :-- | --: | --: |
| Palavra | 66,8% (61,4 a 72,2) | 95,1% (93,0 a 96,9) |
| Significado | 58,4% (53,2 a 63,3) | 55,2% (50,1 a 59,8) |
| Híbrida | 65,1% (59,8 a 70,1) | 94,5% (92,4 a 96,3) |
| **Reordenada** | **69,1%** (63,7 a 74,2) | **97,5%** (95,9 a 98,8) |

**Outras medidas, na prova**

| Busca | Entre os 5, pelo assunto | Entre os 5, com nome ou número | O próprio contrato em 1º, pelo assunto |
| :-- | --: | --: | --: |
| Palavra | 84,5% | 99,6% | 55,4% |
| Significado | 84,6% | 73,4% | 48,1% |
| Híbrida | 87,0% | 99,1% | 56,3% |
| Reordenada | 87,2% | 99,6% | 57,0% |

Ganho da reordenada sobre a palavra: 2,3 pontos pelo assunto (0,5 a 4,3) e 2,5 com nome ou número (1,1 a 4,1). A híbrida mudou -1,7 (-4,3 a +0,8) e -0,5 (-1,6 a +0,4).

Nos contratos do ajuste, a reordenada fez 87,5% e 97,7%. A queda pelo assunto tem causa: 225 das 753 perguntas da prova pedem um contrato cujo objeto se repete, palavra por palavra, com outro valor. A maior parte são 71 credenciamentos de plano de saúde. A pergunta não diz qual, então nenhuma busca tem como saber. Sem essas perguntas, a reordenada faz 91,7% e a palavra 88,5%. Só nelas, as duas fazem 16%.

**Recusa, na prova**

| Busca | Recusou as 15 perguntas sem resposta | Recusou com o contrato certo retirado | Recusou pergunta que tinha resposta |
| :-- | --: | --: | --: |
| Palavra | 14 | 69,9% | 6,9% |
| Significado | 1 | 6,5% | 3,2% |
| Híbrida | 14 | 70,3% | 6,5% |
| Reordenada | 15 | 70,0% | 5,5% |

Quinze perguntas são poucas: 15 de 15 ainda é compatível com cerca de 20% de falha. No teste mais duro, a reordenada respondeu com um contrato parecido em 3 de cada 10.

**Erros.** Lidos um a um, 30 dos 62 erros fora dos objetos repetidos: 21 eram contratos irmãos da mesma licitação, 5 eram perguntas que servem a vários contratos, 3 só tinham como pista um nome retirado e 1 era um contrato publicado duas vezes. Essa leitura foi feita na primeira rodada.

**A prova foi aberta seis vezes.** Nenhum parâmetro foi escolhido pelos números dela, mas ela já não é um primeiro olhar.

| Rodada | O que mudou antes dela | Reordenada, pelo assunto | Reordenada, com nome ou número |
| :-- | :-- | --: | --: |
| 1 | Primeira medida | 68,9% | 97,3% |
| 2 | Perguntas curtas minhas eram recusadas à toa | 68,9% | 97,4% |
| 3 | Mais nomes retirados e vetores refeitos | 69,2% | 97,1% |
| 4 | Plural de palavras como "pneus" | 69,2% | 97,1% |
| 5 | "Compra" e "serviço" deixaram de contar como pista | 69,1% | 97,1% |
| 6 | Últimos nomes retirados dos contratos e das perguntas | 69,1% | 97,5% |

**O que rodou:** 54 testes, inclusive as mesmas respostas em Python e JavaScript e o armazém de vetores em Postgres 16 com pgvector 0.6.0. Também o lint, a avaliação completa e a API sobre o Postgres.

A cada envio, o GitHub Actions roda os testes com Postgres, falha se o acerto cair, monta a imagem Docker e a liga.

**O que não rodou:** o `docker compose` e o Terraform. Foram escritos e nunca executados. Nada foi criado na AWS.

## Como rodar

Precisa de Python 3.12 e [uv](https://docs.astral.sh/uv/). O Node só é usado pelo teste que compara os dois motores.

```bash
uv sync
uv run pytest                              # o teste do Postgres precisa de ARQUIVO_PG_URL
uv run python -m arquivo.avaliar           # refaz as tabelas acima
uv run python -m arquivo.avaliar --travar  # falha se o acerto cair meio ponto
uv run uvicorn arquivo.api:app             # http://localhost:8000/docs
```

```bash
curl localhost:8000/responder -H 'content-type: application/json' \
  -d '{"pergunta": "Quanto custou a compra de chuteiras?"}'
```

`uv run python -m arquivo.exportar --saida PASTA` grava os arquivos que o motor do navegador carrega. A tela da demonstração fica no portfólio, não aqui.

### Refazer do zero

`treino/tudo.sh` recebe os dois arquivos de origem e a pasta do E5. Os comentários do script e de `treino/e5.py` dizem de onde vem cada um. Os arquivos de origem não estão aqui porque trazem nomes de pessoas. Treinar de novo muda um pouco os números. Numa das vezes, a busca por significado mudou cerca de 1 ponto.

## Limites

- O Llama 3.1 escreveu as perguntas lendo os contratos, então elas repetem as palavras deles. Isso favorece a busca por palavra. Gente de verdade pergunta de outro jeito.
- São 549 contratos de um governo só, de 2018 a 2022. Nada foi medido com milhões.
- O valor mostrado vem do conjunto de dados. Ler o valor no texto por regras bate em 540 de 549.
- O conjunto tem erros. Cinco contratos tinham área em hectares no lugar do valor e saíram. Saíram também 49 perguntas que já traziam a resposta. Pelo menos um valor é o do empenho, não o do contrato, e ficou.
- Os nomes saíram por regras e foram conferidos com um reconhecedor de nomes. Isso não garante zero. Firma com o nome do dono fica, porque é empresa registrada. Lugar com nome de pessoa também fica.

## Arquivos

- `arquivo/`: limpeza, as quatro buscas, recusa, API e avaliação.
- `navegador/motor.js`: o mesmo motor para o navegador.
- `treino/`: como a tabela de palavras, os pesos e os limiares foram aprendidos.
- `dados/`: contratos limpos, perguntas, vetores e medidas.
- `testes/`, `infra/`, `Dockerfile`, `docker-compose.yml`, `.github/`: testes e publicação.

## Créditos

Contratos e perguntas: [DiarioOficial-Contratos-BR-GT](https://huggingface.co/datasets/valxntim/DiarioOficial-Contratos-BR-GT), de Gustavo Valentim, Universidade de Brasília (CC BY 4.0). As mudanças estão em [`dados/LICENCA-DOS-DADOS.md`](dados/LICENCA-DOS-DADOS.md). Vetores: [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) (MIT). Parte da lista de palavras: [wordfreq](https://github.com/rspeer/wordfreq) (CC BY-SA 4.0).

## Licença

[MIT](LICENSE) para o código. Os dados têm licença própria. Feito por [Guilherme Pinheiro de Oliveira](https://full-stack-ai-portfolio.vercel.app/).
