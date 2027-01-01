"""Professor: multilingual-e5-small em ONNX int8 (MIT, intfloat; conversão Xenova).

Veio do pacote npm `researchbook-e5-multi` 1.0.0, que republica os arquivos do Hugging Face sem mudar.
O sha256 é conferido aqui e é o mesmo de outro pacote npm, de outro autor (`dsh-plugin-discover-model`).
"""
import hashlib
from pathlib import Path

import numpy as np

SHA = {
    "model_quantized.onnx": "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193",
    "tokenizer.json": "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
}


class E5:
    def __init__(self, pasta, linhas=2):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        pasta = Path(pasta)
        for nome, certo in SHA.items():
            h = hashlib.sha256((pasta / nome).read_bytes()).hexdigest()
            if h != certo:
                raise ValueError(f"{nome}: sha256 {h} não é o esperado")
        o = ort.SessionOptions()
        o.intra_op_num_threads = linhas
        self.s = ort.InferenceSession(str(pasta / "model_quantized.onnx"), o, providers=["CPUExecutionProvider"])
        self.t = Tokenizer.from_file(str(pasta / "tokenizer.json"))
        self.t.enable_truncation(512)

    def __call__(self, textos, lote=32):
        """Média dos vetores dos pedaços, tamanho 1. Cada texto já vem com 'query: ' ou 'passage: '."""
        enc = [self.t.encode(x).ids for x in textos]
        ordem = sorted(range(len(enc)), key=lambda i: len(enc[i]))
        saida = np.zeros((len(enc), 384), np.float32)
        for a in range(0, len(ordem), lote):
            ix = ordem[a : a + lote]
            n = max(len(enc[i]) for i in ix)
            ids = np.ones((len(ix), n), np.int64)
            m = np.zeros((len(ix), n), np.int64)
            for r, i in enumerate(ix):
                ids[r, : len(enc[i])] = enc[i]
                m[r, : len(enc[i])] = 1
            h = self.s.run(None, {"input_ids": ids, "attention_mask": m, "token_type_ids": np.zeros_like(ids)})[0]
            v = (h * m[..., None]).sum(1) / m.sum(1, keepdims=True)
            saida[ix] = v / np.linalg.norm(v, axis=1, keepdims=True)
        return saida
