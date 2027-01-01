#!/usr/bin/env bash
# Refaz tudo a partir dos dois arquivos de https://huggingface.co/datasets/valxntim/DiarioOficial-Contratos-BR-GT
# e da pasta do E5 (origem em treino/e5.py). Leva uns 8 minutos em 2 CPUs.
# treino/tudo.sh base_a_objeto_maior.jsonl base_b_extrato_maior.jsonl PASTA_DO_E5
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PYTHON:-"uv run --group treino python"}
$PY -m arquivo.preparar --a "$1" --b "$2"
$PY treino/vetores.py "$3"
$PY treino/mapa.py
$PY treino/modelo.py
$PY -m arquivo.avaliar --gravar
$PY treino/referencia.py "$3"
