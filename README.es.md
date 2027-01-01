# Arquivo Vivo

**Pregunta cuánto costó un contrato público y compara cuatro búsquedas: cuál lo encuentra, cuál se pierde y cuál se niega a responder.**

[English](README.md) · [Português](README.pt-BR.md) · Español

![Cuatro líneas salen de una pregunta sobre control de palomas y llegan a hojas de contrato agrupadas por tema. Tres llegan a la correcta. Una tarjeta muestra el valor y el fragmento resaltado](docs/screen.webp)

**[Ábrelo en el navegador](https://full-stack-ai-portfolio.vercel.app/projects?p=arquivo)** (pantalla en portugués, inglés, español y chino; los contratos están en portugués)

## El problema

Quien arma un sistema que responde a partir de documentos tiene que elegir la búsqueda: por palabra, por significado o las dos. Muchas veces se elige por moda. Y cuando el documento no existe, muchos sistemas responden igual.

Este proyecto mide esa elección en contratos reales del Distrito Federal de Brasil, con 3.245 preguntas.

## Cómo funciona

1. Los nombres de personas, las firmas y los documentos personales salen de los contratos antes de indexar nada.
2. **Palabra:** BM25 con acentos, plurales y números tratados para el portugués.
3. **Significado:** los vectores de los contratos vienen de multilingual-e5-small. El de la pregunta viene de una tabla de 2 MB con 16 mil palabras, entrenada para imitar al modelo, que entero pesa 118 MB.
4. **Híbrida:** una suma calibrada de las dos.
5. **Reordenada:** los 30 primeros de la híbrida reciben 14 señales simples, como "¿los números coinciden?", y un peso aprendido para cada una.
6. Cada búsqueda decide si responde o rechaza. La respuesta trae el valor y el fragmento.

Ningún modelo de lenguaje responde aquí. El mismo motor corre en Python y en el navegador.

## Arquitectura

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/architecture.es-dark.svg">
  <img alt="La pregunta pasa por una búsqueda por palabra y otra por significado en 549 contratos. Una suma calibrada elige 30 candidatos y un reordenador pequeño y entrenado decide el orden. El rechazo solo deja salir la respuesta cuando el contrato cubre la pregunta. La persona recibe el valor y el fragmento que lo prueba." src="docs/readme/architecture.es.svg">
</picture>

## Lo que muestra la prueba

- **La búsqueda por palabra es difícil de superar.** La híbrida no la superó. La reordenada sí, por poco más de 2 puntos.
- **El significado solo falla cuando la pregunta tiene un nombre o un número:** 55% contra 95%.
- **El significado solo casi nunca sabe rechazar.** Siempre hay un vecino más cercano.
- **Pero encuentra lo que las palabras pierden.** "Conserto de elevador" (arreglo de ascensor) encuentra un contrato que dice "manutenção" (mantenimiento).

## Decisiones de diseño

| Decisión | Por qué | Lo que cuesta |
| --- | --- | --- |
| Una tabla pequeña en lugar de E5 entero en el navegador | La página descarga 2 MB, no 118 MB | El 1.er lugar baja de 65,3% a 58,4% por tema, y de 72,8% a 55,2% con nombre o número |
| Reordenador lineal con 14 señales legibles | Se puede leer cada peso, y los árboles de decisión fueron un poco peores | Solo aprende lo que miden las señales |
| Suma calibrada en lugar de fusión por posición (RRF) | En el ajuste, con E5 entero, RRF llevó las preguntas con número de 96% a 83% | Un peso más para ajustar |
| El rechazo mira las palabras raras de la pregunta | La nota del vector casi no separa lo correcto de lo incorrecto | Tres de las cuatro búsquedas rechazan sinónimos |
| Nombres de personas retirados, también de las preguntas | Nadie los necesita para encontrar un valor | Algunas preguntas perdieron su única pista |
| Vectores en memoria, Postgres opcional | 549 contratos caben en 70 KB | Nada se midió a gran escala |

## Patrones usados en el código

| Patrón | Dónde |
| :-- | :-- |
| El mismo motor en dos lenguajes, comprobado por una prueba | [`arquivo/motor.py`](arquivo/motor.py), [`navegador/motor.js`](navegador/motor.js), [`testes/test_paridade.py`](testes/test_paridade.py) |
| Búsqueda amplia, luego reordena pocos | [`arquivo/reordenar.py`](arquivo/reordenar.py) (`sinais`) |
| Modelo pequeño que imita a uno grande (destilación) | [`treino/aprender.py`](treino/aprender.py) |
| Rechazo por debajo de un umbral, uno por búsqueda | `SINAIS_RECUSA`, [`treino/recusa.py`](treino/recusa.py) |
| Almacén de vectores detrás de una interfaz | [`arquivo/armazem.py`](arquivo/armazem.py) (`EmMemoria`, `PgVector`) |
| La prueba falla cuando baja el acierto | [`arquivo/avaliar.py`](arquivo/avaliar.py) (`travar`) |
| Ajuste y prueba separados por archivo de origen | `PDFS_AJUSTE` |
| Registro estructurado, sin el texto de la pregunta | [`arquivo/telemetria.py`](arquivo/telemetria.py) |


## Cómo se probó

Los contratos vienen de 58 ediciones del diario oficial. Los 298 de 36 ediciones sirvieron para el ajuste. Los 251 de las otras 22 son la prueba. "Correcto" es el contrato de la pregunta, u otro con el mismo objeto y el mismo valor. Entre paréntesis, el intervalo del 95%, sorteando contratos y no preguntas.

**1.er lugar, en la prueba**

| Búsqueda | Por tema (753 preguntas) | Con nombre o número (734) |
| :-- | --: | --: |
| Palabra | 66,8% (61,4 a 72,2) | 95,1% (93,0 a 96,9) |
| Significado | 58,4% (53,2 a 63,3) | 55,2% (50,1 a 59,8) |
| Híbrida | 65,1% (59,8 a 70,1) | 94,5% (92,4 a 96,3) |
| **Reordenada** | **69,1%** (63,7 a 74,2) | **97,5%** (95,9 a 98,8) |

**Otras medidas, en la prueba**

| Búsqueda | Entre los 5, por tema | Entre los 5, con nombre o número | El propio contrato en 1.er lugar, por tema |
| :-- | --: | --: | --: |
| Palabra | 84,5% | 99,6% | 55,4% |
| Significado | 84,6% | 73,4% | 48,1% |
| Híbrida | 87,0% | 99,1% | 56,3% |
| Reordenada | 87,2% | 99,6% | 57,0% |

Ganancia de la reordenada sobre la palabra: 2,3 puntos por tema (0,5 a 4,3) y 2,5 con nombre o número (1,1 a 4,1). La híbrida cambió -1,7 (-4,3 a +0,8) y -0,5 (-1,6 a +0,4).

En los contratos del ajuste, la reordenada logró 87,5% y 97,7%. La caída por tema tiene una causa: 225 de las 753 preguntas de la prueba piden un contrato cuyo objeto se repite, palabra por palabra, con otro valor. La mayoría son 71 acuerdos de un plan de salud. La pregunta no dice cuál, así que ninguna búsqueda puede saberlo. Sin esas preguntas, la reordenada logra 91,7% y la palabra 88,5%. Solo en ellas, las dos logran 16%.

**Rechazo, en la prueba**

| Búsqueda | Rechazó las 15 preguntas sin respuesta | Rechazó con el contrato correcto retirado | Rechazó una pregunta que tenía respuesta |
| :-- | --: | --: | --: |
| Palabra | 14 | 69,9% | 6,9% |
| Significado | 1 | 6,5% | 3,2% |
| Híbrida | 14 | 70,3% | 6,5% |
| Reordenada | 15 | 70,0% | 5,5% |

Quince preguntas son pocas: 15 de 15 todavía es compatible con cerca de 20% de fallas. En la prueba más dura, la reordenada respondió con un contrato parecido 3 de cada 10 veces.

**Errores.** Leídos uno por uno, 30 de los 62 errores fuera de los objetos repetidos: 21 eran contratos hermanos de la misma licitación, 5 eran preguntas que sirven para varios contratos, 3 solo tenían como pista un nombre retirado y 1 era un contrato publicado dos veces. Esa lectura se hizo en la primera ronda.

**La prueba se abrió seis veces.** Ningún parámetro se eligió por sus números, pero ya no es una primera mirada.

| Ronda | Qué cambió antes | Reordenada, por tema | Reordenada, con nombre o número |
| :-- | :-- | --: | --: |
| 1 | Primera medida | 68,9% | 97,3% |
| 2 | Mis propias preguntas cortas se rechazaban sin motivo | 68,9% | 97,4% |
| 3 | Más nombres retirados y vectores rehechos | 69,2% | 97,1% |
| 4 | Plural de palabras como "pneus" | 69,2% | 97,1% |
| 5 | "Compra" y "serviço" (servicio) dejaron de contar como pista | 69,1% | 97,1% |
| 6 | Últimos nombres retirados de los contratos y de las preguntas | 69,1% | 97,5% |

**Qué se ejecutó:** 54 pruebas, incluidas las mismas respuestas en Python y JavaScript y el almacén de vectores en Postgres 16 con pgvector 0.6.0. También el lint, la evaluación completa y la API sobre Postgres.

En cada envío, GitHub Actions ejecuta las pruebas con Postgres, falla si baja el acierto, construye la imagen Docker y la arranca.

**Qué no se ejecutó:** `docker compose` y Terraform. Se escribieron y nunca se ejecutaron. No se creó nada en AWS.

## Cómo ejecutarlo

Necesita Python 3.12 y [uv](https://docs.astral.sh/uv/). Node solo lo usa la prueba que compara los dos motores.

```bash
uv sync
uv run pytest                              # la prueba de Postgres necesita ARQUIVO_PG_URL
uv run python -m arquivo.avaliar           # rehace las tablas de arriba
uv run python -m arquivo.avaliar --travar  # falla si el acierto baja medio punto
uv run uvicorn arquivo.api:app             # http://localhost:8000/docs
```

```bash
curl localhost:8000/responder -H 'content-type: application/json' \
  -d '{"pergunta": "Quanto custou a compra de chuteiras?"}'
```

`uv run python -m arquivo.exportar --saida CARPETA` escribe los archivos que carga el motor del navegador. La pantalla de la demostración está en el portafolio, no aquí.

### Rehacer desde cero

`treino/tudo.sh` recibe los dos archivos de origen y la carpeta de E5. Los comentarios del script y de `treino/e5.py` dicen de dónde viene cada uno. Los archivos de origen no están aquí porque traen nombres de personas. Entrenar de nuevo cambia un poco los números. En una de las veces, la búsqueda por significado cambió cerca de 1 punto.

## Límites

- Llama 3.1 escribió las preguntas leyendo los contratos, así que repiten sus palabras. Eso favorece la búsqueda por palabra. La gente real pregunta de otra manera.
- Son 549 contratos de un solo gobierno, de 2018 a 2022. Nada se midió con millones.
- El valor que se muestra viene del conjunto de datos. Leerlo en el texto con reglas coincide en 540 de 549.
- El conjunto tiene errores. Cinco contratos tenían un área en hectáreas en lugar del valor y salieron. También salieron 49 preguntas que ya traían la respuesta. Al menos un valor es el de la reserva presupuestaria, no el del contrato, y se quedó.
- Los nombres salieron con reglas y se comprobaron con un reconocedor de nombres. Eso no garantiza cero. La firma con el nombre del dueño se queda, porque es una empresa registrada. Los lugares con nombre de persona también.

## Archivos

- `arquivo/`: limpieza, las cuatro búsquedas, rechazo, API y evaluación.
- `navegador/motor.js`: el mismo motor para el navegador.
- `treino/`: cómo se aprendieron la tabla de palabras, los pesos y los umbrales.
- `dados/`: contratos limpios, preguntas, vectores y medidas.
- `testes/`, `infra/`, `Dockerfile`, `docker-compose.yml`, `.github/`: pruebas y despliegue.

## Créditos

Contratos y preguntas: [DiarioOficial-Contratos-BR-GT](https://huggingface.co/datasets/valxntim/DiarioOficial-Contratos-BR-GT), de Gustavo Valentim, Universidad de Brasilia (CC BY 4.0). Los cambios están en [`dados/LICENCA-DOS-DADOS.md`](dados/LICENCA-DOS-DADOS.md). Vectores: [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) (MIT). Parte de la lista de palabras: [wordfreq](https://github.com/rspeer/wordfreq) (CC BY-SA 4.0).

## Licencia

[MIT](LICENSE) para el código. Los datos tienen su propia licencia. Hecho por [Guilherme Pinheiro de Oliveira](https://full-stack-ai-portfolio.vercel.app/).
