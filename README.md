# Arquivo Vivo

**Ask how much a public contract cost and compare four searches: which one finds it, which one gets lost and which one refuses.**

English · [Português](README.pt-BR.md) · [Español](README.es.md)

![Four lines leave a question about pest control and reach small contract sheets grouped by subject. Three reach the right one. A card shows the amount and the highlighted passage](docs/screen.webp)

**[Try it in the browser](https://full-stack-ai-portfolio.vercel.app/projects?p=arquivo)** (screen in Portuguese, English, Spanish and Chinese; the contracts are in Portuguese)

## The problem

Anyone who builds a system that answers from documents has to pick a search: by word, by meaning or both. The choice is often made by fashion. And when the document does not exist, many systems answer anyway.

This project measures the choice on real contracts from the Federal District of Brazil, with 3,245 questions.

## How it works

1. People's names, signatures and tax IDs are removed from the contracts before anything is indexed.
2. **Word:** BM25 with accents, plurals and numbers handled for Portuguese.
3. **Meaning:** contract vectors come from multilingual-e5-small. The question vector comes from a 2 MB table of 16,000 words trained to imitate it, because the full model weighs 118 MB.
4. **Hybrid:** a calibrated sum of the two.
5. **Reranked:** the first 30 of the hybrid get 14 simple signals, such as "do the numbers match?", and one learned weight for each.
6. Each search decides whether to answer or refuse. The answer carries the amount and the passage.

There is no language model answering here. The same engine runs in Python and in the browser.

## Architecture

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/architecture-dark.svg">
  <img alt="The question runs a word search and a meaning search over 549 contracts. A calibrated sum picks 30 candidates and a small trained reranker orders them. The refusal check lets the answer out only when the contract covers the question. The person gets the amount and the passage that proves it." src="docs/readme/architecture.svg">
</picture>

## What the proof shows

- **Word search is hard to beat.** The hybrid did not beat it. The reranker did, by a little more than 2 points.
- **Meaning alone fails when the question has a name or a number:** 55% against 95%.
- **Meaning alone almost never knows when to refuse.** There is always a closest neighbor.
- **But it finds what the words miss.** "Conserto de elevador" (elevator repair) finds a contract that says "manutenção" (maintenance).

## Design decisions

| Decision | Why | What it costs |
| --- | --- | --- |
| A small table instead of the full E5 in the browser | The page downloads 2 MB, not 118 MB | First place drops from 65.3% to 58.4% by subject, and from 72.8% to 55.2% with a name or number |
| Linear reranker with 14 readable signals | Each weight can be read, and decision trees did slightly worse | It only learns what the signals measure |
| Calibrated sum instead of rank fusion (RRF) | In tuning, with the full E5, RRF took questions with numbers from 96% to 83% | One more weight to tune |
| Refusal looks at the rare words of the question | The vector score barely separates right from wrong | Synonyms are refused by three of the four searches |
| People's names removed, also from the questions | Nobody needs them to find an amount | A few questions lost their only clue |
| Vectors in memory, Postgres optional | 549 contracts fit in 70 KB | Not measured at large scale |

## Patterns used in the code

| Pattern | Where |
| :-- | :-- |
| Same engine in two languages, checked by a test | [`arquivo/motor.py`](arquivo/motor.py), [`navegador/motor.js`](navegador/motor.js), [`testes/test_paridade.py`](testes/test_paridade.py) |
| Retrieve broadly, then rerank a few | [`arquivo/reordenar.py`](arquivo/reordenar.py) (`sinais`) |
| Small model that imitates a large one (distillation) | [`treino/aprender.py`](treino/aprender.py) |
| Refusal below a threshold, one per search | `SINAIS_RECUSA`, [`treino/recusa.py`](treino/recusa.py) |
| Vector store behind an interface | [`arquivo/armazem.py`](arquivo/armazem.py) (`EmMemoria`, `PgVector`) |
| Tests fail when accuracy drops | [`arquivo/avaliar.py`](arquivo/avaliar.py) (`travar`) |
| Tuning and proof split by source file | `PDFS_AJUSTE` |
| Structured log without the question text | [`arquivo/telemetria.py`](arquivo/telemetria.py) |


## How it was tested

The contracts come from 58 issues of the official gazette. The 298 from 36 issues were used for tuning. The 251 from the other 22 are the proof. "Right" means the contract of the question, or another with the same object and the same amount. In parentheses, the 95% interval, drawing contracts and not questions.

**First place, on the proof**

| Search | By subject (753 questions) | With a name or number (734) |
| :-- | --: | --: |
| Word | 66.8% (61.4 to 72.2) | 95.1% (93.0 to 96.9) |
| Meaning | 58.4% (53.2 to 63.3) | 55.2% (50.1 to 59.8) |
| Hybrid | 65.1% (59.8 to 70.1) | 94.5% (92.4 to 96.3) |
| **Reranked** | **69.1%** (63.7 to 74.2) | **97.5%** (95.9 to 98.8) |

**Other measures, on the proof**

| Search | Among the first 5, by subject | Among the first 5, name or number | Exact contract first, by subject |
| :-- | --: | --: | --: |
| Word | 84.5% | 99.6% | 55.4% |
| Meaning | 84.6% | 73.4% | 48.1% |
| Hybrid | 87.0% | 99.1% | 56.3% |
| Reranked | 87.2% | 99.6% | 57.0% |

Gain of the reranker over word search: 2.3 points by subject (0.5 to 4.3) and 2.5 with a name or number (1.1 to 4.1). The hybrid changed by -1.7 (-4.3 to +0.8) and -0.5 (-1.6 to +0.4).

On the tuning contracts the reranker got 87.5% and 97.7%. The fall by subject has a cause: 225 of the 753 proof questions ask for a contract whose object repeats word for word with another amount. Most are 71 health plan agreements. The question does not say which one, so no search can know. Without those questions, the reranker gets 91.7% and word search 88.5%. On them, both get 16%.

**Refusal, on the proof**

| Search | Refused the 15 questions with no answer | Refused when the right contract was taken out | Refused a question that had an answer |
| :-- | --: | --: | --: |
| Word | 14 | 69.9% | 6.9% |
| Meaning | 1 | 6.5% | 3.2% |
| Hybrid | 14 | 70.3% | 6.5% |
| Reranked | 15 | 70.0% | 5.5% |

Fifteen questions are few: 15 of 15 is still compatible with about 20% of failures. In the harder test, the reranker answered with a similar contract 3 times in 10.

**Errors.** Read one by one, 30 of the 62 errors outside the repeated objects: 21 were sibling contracts from the same bidding, 5 were questions that fit several contracts, 3 had only a removed name as a clue and 1 was a contract published twice. This reading was done on the first round.

**The proof was opened six times.** No parameter was chosen by its numbers, but it is no longer a first look.

| Round | What changed before it | Reranked, by subject | Reranked, name or number |
| :-- | :-- | --: | --: |
| 1 | First measure | 68.9% | 97.3% |
| 2 | My own short questions were being refused for no reason | 68.9% | 97.4% |
| 3 | More names removed, vectors rebuilt | 69.2% | 97.1% |
| 4 | Plural of words such as "pneus" | 69.2% | 97.1% |
| 5 | "Compra" (purchase) and "serviço" (service) stopped counting as clues | 69.1% | 97.1% |
| 6 | Last names removed from contracts and questions | 69.1% | 97.5% |

**What ran:** 54 tests, including the same answers in Python and JavaScript and the vector store on Postgres 16 with pgvector 0.6.0. Also the lint, the full evaluation and the API on top of Postgres.

On every push, GitHub Actions runs the tests against Postgres, fails if accuracy drops, builds the Docker image and starts it.

**What has not run:** `docker compose` and the Terraform. They were written and never executed. Nothing was created on AWS.

## Run it

Needs Python 3.12 and [uv](https://docs.astral.sh/uv/). Node is used only by the test that compares the two engines.

```bash
uv sync
uv run pytest                              # the Postgres test needs ARQUIVO_PG_URL
uv run python -m arquivo.avaliar           # rebuilds the tables above
uv run python -m arquivo.avaliar --travar  # fails if accuracy drops half a point
uv run uvicorn arquivo.api:app             # http://localhost:8000/docs
```

```bash
curl localhost:8000/responder -H 'content-type: application/json' \
  -d '{"pergunta": "Quanto custou a compra de chuteiras?"}'
```

`uv run python -m arquivo.exportar --saida FOLDER` writes the files the browser engine loads. The screen of the demo is in the portfolio, not here.

### Rebuild from scratch

`treino/tudo.sh` takes the two source files and the E5 folder. The comments in the script and in `treino/e5.py` say where each comes from. The source files are not here because they carry people's names. Training again changes the numbers a little. In one rebuild, meaning search moved by about 1 point.

## Limits

- Llama 3.1 wrote the questions while reading the contracts, so they repeat their words. That favors word search. Real people ask differently.
- 549 contracts from one government, from 2018 to 2022. Nothing was measured with millions.
- The amount shown comes from the dataset. Reading it from the text by rules matches in 540 of 549.
- The dataset has mistakes. Five contracts had an area in hectares as the amount and left. So did 49 questions that already carried the answer. At least one amount is a budget reservation, not the contract value, and stayed.
- Names were removed by rules and checked with a name recognizer. That does not guarantee zero. Firms named after their owner stay, because they are registered companies. So do places named after people.

## Files

- `arquivo/`: cleaning, the four searches, refusal, API and evaluation.
- `navegador/motor.js`: the same engine for the browser.
- `treino/`: how the word table, the weights and the thresholds were learned.
- `dados/`: clean contracts, questions, vectors and measures.
- `testes/`, `infra/`, `Dockerfile`, `docker-compose.yml`, `.github/`: tests and deployment.

## Credits

Contracts and questions: [DiarioOficial-Contratos-BR-GT](https://huggingface.co/datasets/valxntim/DiarioOficial-Contratos-BR-GT), by Gustavo Valentim, University of Brasília (CC BY 4.0). Changes are listed in [`dados/LICENCA-DOS-DADOS.md`](dados/LICENCA-DOS-DADOS.md). Vectors: [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) (MIT). Part of the word list: [wordfreq](https://github.com/rspeer/wordfreq) (CC BY-SA 4.0).

## License

[MIT](LICENSE) for the code. The data keeps its own license. Built by [Guilherme Pinheiro de Oliveira](https://full-stack-ai-portfolio.vercel.app/).
