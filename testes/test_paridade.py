"""O navegador e o servidor têm que dar a mesma lista, a mesma nota e a mesma recusa."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from arquivo.motor import CAMINHOS, DADOS, ler_linhas

RAIZ = Path(__file__).resolve().parents[1]
ROTEIRO = """
import { readFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'
const m = await import(pathToFileURL(process.argv[1] + '/motor.js'))
await m.abrir(pathToFileURL(process.argv[1] + '/').href)
const qs = JSON.parse(readFileSync(0, 'utf8')), saida = []
for (const q of qs) for (const c of m.CAMINHOS) {
  const b = m.buscar(q, c).lista, r = m.responder(q, c)
  saida.push({ i: b.map((x) => x.i), nota: b.map((x) => x.nota), recusou: r.recusou, certeza: r.certeza, valor: r.valor })
}
process.stdout.write(JSON.stringify(saida))
"""


@pytest.mark.skipif(not shutil.which("node"), reason="sem node")
def test_python_e_javascript_iguais(motor, perguntas, tmp_path):
    subprocess.run(["python", "-m", "arquivo.exportar", "--saida", str(tmp_path)], check=True, cwd=RAIZ)
    qs = [q["q"] for q in perguntas[::16]] + [q["q"] for q in ler_linhas(DADOS / "sem_base.jsonl")]
    qs += ["enrgia eletrca", "asdfgh", "Quanto custou a gasolina?", "mesas"]
    r = subprocess.run(["node", "--input-type=module", "-e", ROTEIRO, str(tmp_path)], input=json.dumps(qs),
                       capture_output=True, text=True, check=True)
    js = iter(json.loads(r.stdout))
    for q in qs:
        for c in CAMINHOS:
            j, p, resp = next(js), motor.buscar(q, c), motor.responder(q, c)
            assert [i for i, _ in p] == j["i"], (q, c)
            assert [n for _, n in p] == pytest.approx(j["nota"], abs=1e-7), (q, c)
            assert (resp.recusou, resp.valor) == (j["recusou"], j["valor"]), (q, c)
            assert resp.certeza == pytest.approx(j["certeza"], abs=1e-7), (q, c)
