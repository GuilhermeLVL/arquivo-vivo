# Dados: crédito e licença

Os arquivos `extratos.jsonl` e `perguntas.jsonl` são derivados do conjunto **DiarioOficial-Contratos-BR-GT**,
de Gustavo Valentim (TCC em Engenharia de Computação, Universidade de Brasília).

- Fonte: https://huggingface.co/datasets/valxntim/DiarioOficial-Contratos-BR-GT
- Licença: Creative Commons Attribution 4.0 (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/
- Textos originais: Diário Oficial do Distrito Federal, documento público.
- As perguntas do conjunto foram escritas por Llama 3.1.

## O que mudou aqui

- Saíram assinantes, gestores, executores, fiscais, testemunhas, CPF e matrícula. Saiu também o nome de pessoa
  física contratada. Empresa e órgão ficaram, inclusive a firma registrada com o nome do dono. O lugar de cada nome mostra `[nome retirado]` ou `pessoa física`.
- As linhas quebradas do PDF foram juntadas.
- Foram acrescentados título curto, órgão, empresa, ano, tema e lugar do valor no texto.
- Saíram 5 extratos de concessão de terra: a resposta do conjunto era a área em hectares, não um valor em reais.
- Saíram 49 perguntas específicas que já traziam a resposta escrita.

`sem_base.jsonl` (30 perguntas que o acervo não responde) foi escrito para este projeto e segue a mesma licença.

Os vetores (`vetores-*.bin`, `vocabulario.json`) foram gerados com o **multilingual-e5-small**, de Liang Wang e outros
(intfloat, licença MIT), na conversão ONNX de Xenova. Parte das palavras de `vocabulario.json` veio do pacote `wordfreq`, e por isso esse arquivo fica sob CC BY-SA 4.0.
