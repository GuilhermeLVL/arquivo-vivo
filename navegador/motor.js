// Motor do Arquivo Vivo. Sem DOM: roda na página, num Worker e no Node.
// As mesmas contas existem em Python (repositório arquivo-vivo) e um teste compara as duas.

const PARADA = new Set(
  ('a o as os um uma uns umas de da do das dos em na no nas nos por para pela pelo pelas pelos ' +
   'com sem sob sobre ao aos e ou que qual quais quanto quanta quantos quantas quem como onde ' +
   'se foi foram ser sera sao era esta este esse essa isso isto seu sua seus suas entre ate ' +
   'mais menos ja nao sim tem ter teve ha houve the of').split(' '))

export const normalizar = (t) => t.normalize('NFD').replace(/\p{Mn}/gu, '').toLowerCase()

export function radical(p) {
  const n = p.length
  if (n < 4 || (p[0] >= '0' && p[0] <= '9')) return p
  if (p.endsWith('oes') || p.endsWith('aes') || p.endsWith('aos')) p = p.slice(0, -3) + 'ao'
  else if (p.endsWith('ais') && n > 4) p = p.slice(0, -2) + 'l'
  else if ((p.endsWith('eis') || p.endsWith('ois') || p.endsWith('uis')) && n > 4) p = p.slice(0, -2) + 'l'
  else if (p.endsWith('res') || p.endsWith('zes') || p.endsWith('ses')) p = p.slice(0, -2)
  else if (p.endsWith('ns')) p = p.slice(0, -2) + 'm'
  else if (p.endsWith('s') && !p.endsWith('ss') && (!p.endsWith('us') || p.endsWith('eus'))) p = p.slice(0, -1)
  if (p.length > 5 && 'aeo'.includes(p[p.length - 1])) p = p.slice(0, -1)
  return p
}

const limparNumero = (t) => t.replace(/(?<=\d)[.\-](?=\d)/g, '')
export const palavras = (t) => limparNumero(normalizar(t)).match(/[a-z0-9]+/g) ?? []
const ehNumero = (p) => p[0] >= '0' && p[0] <= '9'
export const termos = (t) =>
  palavras(t).filter((p) => !PARADA.has(p)).map((p) => radical(ehNumero(p) ? p.replace(/^0+/, '') || '0' : p))

// Jeitos de perguntar preço. Não dizem qual é o contrato, então não contam na cobertura da pergunta.
const FORMULA = new Set(
  ('valor valores custo custos custou custaram custa custam custar custava preco ' +
   'precos pagar pagou pagaram pago paga pagos pagas pagamos gasto gastos ' +
   'gastou gastaram gastar investido investidos investida investiu investiram investimento montante quantia ' +
   'total totais destinado destinados destinada previsto prevista previstos orcado orcamento financeiro ' +
   'financeira reais dinheiro envolvido envolvida estimado estimada saiu saber quero gostaria ' +
   'diga informe mostre contrato contratos contratacao contratado contratada firmado assinado celebrado ' +
   'estabelecido governo ' +
   'compra compras comprar comprou compraram aquisicao aquisicoes adquirir adquiriu servico servicos prestacao fornecimento realizacao execucao empresa').trim().split(' ').map(radical))

// ---------------------------------------------------------------- palavra (BM25)
const K1 = 0.9, B = 0.85, PESO_OBJETO = 1

const contar = (lista) => {
  const c = new Map()
  for (const t of lista) c.set(t, (c.get(t) ?? 0) + 1)
  return c
}

function montarPalavra(docs) {
  const postagens = new Map(), tamanho = []
  docs.forEach((d, i) => {
    const c = contar(termos(d.texto))
    let tam = 0
    for (const f of c.values()) tam += f
    for (const [t, f] of contar(termos(d.objeto))) c.set(t, (c.get(t) ?? 0) + f * PESO_OBJETO)
    tamanho.push(tam)
    for (const [t, f] of c) {
      if (!postagens.has(t)) postagens.set(t, [])
      postagens.get(t).push([i, f])
    }
  })
  const media = tamanho.reduce((a, b) => a + b, 0) / docs.length
  const idf = (t) => {
    const n = postagens.get(t)?.length ?? 0
    return n ? Math.log(1 + (docs.length - n + 0.5) / (n + 0.5)) : 0
  }
  const pesoNo = (f, i) => f * (K1 + 1) / (f + K1 * (1 - B + B * tamanho[i] / media))
  return {
    idf, postagens, pesoNo,
    notas(pergunta) {
      const s = new Float64Array(docs.length)
      for (const t of [...new Set(termos(pergunta))].sort()) {
        const w = idf(t)
        for (const [i, f] of postagens.get(t) ?? []) s[i] += w * pesoNo(f, i)
      }
      return s
    },
  }
}

const ordenar = (notas) => Array.from(notas.keys()).sort((a, b) => notas[b] - notas[a] || a - b)

// ---------------------------------------------------------------- significado
// Os vetores dos extratos vêm do multilingual-e5-small. O da pergunta é a soma dos vetores
// das palavras numa tabela pequena, treinada para imitar o E5. Tudo em int8.
const DIM = 128

/** Uma troca, sobra, falta ou inversão de letras. */
function distanciaUm(a, b) {
  if (Math.abs(a.length - b.length) > 1) return false
  let i = 0
  while (i < Math.min(a.length, b.length) && a[i] === b[i]) i++
  if (a.length === b.length) {
    return a.slice(i + 1) === b.slice(i + 1) ||
      (i + 1 < a.length && a[i] === b[i + 1] && a[i + 1] === b[i] && a.slice(i + 2) === b.slice(i + 2))
  }
  return a.length > b.length ? a.slice(i + 1) === b.slice(i) : a.slice(i) === b.slice(i + 1)
}

function montarSignificado(vocab, binPalavras, binDocs) {
  const n = vocab.length
  const escala = new Float32Array(binPalavras, 0, n)
  const tabela = new Int8Array(binPalavras, n * 4, n * DIM)
  const cru = new Int8Array(binDocs)
  const nd = cru.length / DIM
  const docs = new Float64Array(cru.length)
  for (let i = 0; i < nd; i++) {
    let s = 0
    for (let k = 0; k < DIM; k++) s += cru[i * DIM + k] ** 2
    s = Math.sqrt(s)
    for (let k = 0; k < DIM; k++) docs[i * DIM + k] = cru[i * DIM + k] / s
  }
  const onde = new Map(vocab.map((t, i) => [t, i]))
  const achar = (t) => {
    const k = onde.get(t)
    if (k !== undefined) return k
    if (t.length < 5 || !/^[a-z]+$/.test(t)) return -1
    return vocab.findIndex((v) => v[0] === t[0] && v.length > 3 && distanciaUm(t, v))
  }
  return {
    notas(pergunta) {
      const ks = [...new Set([...new Set(termos(pergunta))].map(achar).filter((k) => k >= 0))].sort((a, b) => a - b)
      const v = new Float64Array(DIM), s = new Float64Array(nd)
      if (!ks.length) return s
      for (const k of ks) for (let e = 0; e < DIM; e++) v[e] += tabela[k * DIM + e] * escala[k]
      let m = 0
      for (const x of v) m += x * x
      m = Math.sqrt(m) + 1e-12
      for (let i = 0; i < nd; i++) {
        let d = 0
        for (let e = 0; e < DIM; e++) d += docs[i * DIM + e] * v[e]
        s[i] = d / m
      }
      return s
    },
  }
}

// ---------------------------------------------------------------- reordenada
const CANDIDATOS = 30
const pares = (ts) => new Set(ts.slice(1).map((t, k) => `${ts[k]} ${t}`))
const inter = (a, b) => { let n = 0; for (const x of a) if (b.has(x)) n++; return n }

const montarFichas = (docs, idf) => docs.map((d) => {
  const t = termos(d.texto), o = termos(d.objeto), obj = new Set(o)
  let pesoObj = 0
  for (const x of [...obj].sort()) pesoObj += idf(x)
  return { tudo: new Set([...t, ...o]), obj, emp: new Set(termos(d.empresa)), pt: pares(t), po: pares(o), pesoObj }
})

/** Os 14 sinais de cada candidato, na ordem do reordenar.py. */
function sinais(pergunta, cand, pal, sig) {
  const ts = termos(pergunta), unicos = [...new Set(ts)].filter((t) => !FORMULA.has(t)).sort(), conj = new Set(unicos)
  const falta = Math.log(1 + (M.docs.length + 0.5) / 0.5)
  const peso = new Map(unicos.map((t) => [t, M.palavra.idf(t) || falta]))
  let total = 0
  for (const t of unicos) total += peso.get(t)
  total ||= 1
  const nums = unicos.filter(ehNumero), ps = pares(ts)
  const maxp = Math.max(...pal) || 1, maxs = Math.max(...sig)
  const lugar = (v) => new Map([...cand].sort((a, b) => v[b] - v[a] || a - b).map((i, k) => [i, k]))
  const op = lugar(pal), os = lugar(sig)
  return cand.map((i) => {
    const f = M.fichas[i]
    const nb = nums.length ? nums.filter((t) => f.tudo.has(t)).length / nums.length : 0
    let ct = 0, co = 0, oq = 0
    for (const t of unicos) {
      if (f.tudo.has(t)) ct += peso.get(t)
      if (f.obj.has(t)) { co += peso.get(t); oq += M.palavra.idf(t) }
    }
    return [
      pal[i] / maxp, sig[i], sig[i] - maxs, 1 / (op.get(i) + 1), 1 / (os.get(i) + 1),
      ct / total, co / total, nb, nums.length ? 1 - nb : 0,
      f.emp.size ? inter(f.emp, conj) / f.emp.size : 0,
      f.pesoObj ? oq / f.pesoObj : 0,
      ps.size ? inter(ps, f.pt) / ps.size : 0, ps.size ? inter(ps, f.po) / ps.size : 0,
      nums.length ? pal[i] / maxp : 0,
    ]
  })
}

// ---------------------------------------------------------------- estado
let M = null
const agora = () => globalThis.performance?.now?.() ?? Date.now()
const ponto = (a, b) => a.reduce((s, x, k) => s + x * b[k], 0)

async function ler(base, nome, tipo = 'json') {
  const url = new URL(nome, base)
  if (url.protocol === 'file:') {
    const { readFile } = await import(/* @vite-ignore */ 'node:fs/promises')
    const b = await readFile(url)
    return tipo === 'json' ? JSON.parse(b.toString('utf8')) : b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength)
  }
  const r = await fetch(url)
  if (!r.ok) throw new Error(`${nome}: ${r.status}`)
  return tipo === 'json' ? r.json() : r.arrayBuffer()
}

export const CAMINHOS = ['palavra', 'significado', 'hibrida', 'reordenada']

/** Carrega tudo (cerca de 1,5 MB comprimido). `base` é a pasta da demo, texto ou URL. */
export async function abrir(base = './') {
  const aqui = globalThis.location?.href ?? import.meta.url
  const raiz = new URL(String(base).replace(/\/?$/, '/'), aqui.startsWith('blob:') ? import.meta.url : aqui)
  const [dados, perguntas, modelo, vocab, bp, bd] = await Promise.all([
    ler(raiz, 'dados.json'), ler(raiz, 'perguntas.json'), ler(raiz, 'modelo.json'), ler(raiz, 'vocabulario.json'),
    ler(raiz, 'vetores-palavras.bin', 'bin'), ler(raiz, 'vetores-docs.bin', 'bin'),
  ])
  const palavra = montarPalavra(dados.docs)
  M = {
    dados, perguntas, modelo, docs: dados.docs, palavra,
    significado: montarSignificado(vocab, bp, bd), fichas: montarFichas(dados.docs, palavra.idf),
  }
  return dados
}

/** Nota de cada extrato. Cada caminho calcula só o que usa, para o tempo ser justo. */
function calcular(pergunta, caminho) {
  const n = M.docs.length
  const pal = caminho === 'significado' ? new Float64Array(n) : M.palavra.notas(pergunta)
  const sig = caminho === 'palavra' ? new Float64Array(n) : M.significado.notas(pergunta)
  if (caminho === 'palavra') return { notas: pal, pal, sig }
  if (caminho === 'significado') return { notas: sig, pal, sig }
  const maxp = Math.max(...pal) || 1
  const hib = pal.map((a, i) => a / maxp + M.modelo.peso_significado * sig[i])
  if (caminho === 'hibrida') return { notas: hib, pal, sig }
  if (caminho !== 'reordenada') throw new Error(`caminho desconhecido: ${caminho}`)
  const cand = ordenar(hib).slice(0, CANDIDATOS)
  const notas = hib.map((h) => h - 1000)
  sinais(pergunta, cand, pal, sig).forEach((x, k) => {
    notas[cand[k]] = Math.round(ponto(M.modelo.pesos_reordenador, x) * 1e9) / 1e9
  })
  return { notas, pal, sig }
}

/** Por que o primeiro lugar ganhou: palavras que bateram e, onde há significado, os assuntos mais próximos. */
function explicar(pergunta, caminho, ordem, notas) {
  const pistas = [], i0 = ordem[0]
  if (caminho !== 'significado') {
    for (const t of new Set(termos(pergunta))) {
      const achou = M.palavra.postagens.get(t)?.find(([i]) => i === i0)
      if (achou) pistas.push({ termo: t, peso: +(M.palavra.idf(t) * M.palavra.pesoNo(achou[1], i0)).toFixed(2) })
    }
    pistas.sort((a, b) => b.peso - a.peso)
  } else if (notas[i0] !== 0) {
    const soma = new Map()
    ordem.slice(0, 10).forEach((i, k) => soma.set(M.docs[i].tema, (soma.get(M.docs[i].tema) ?? 0) + 1 / (k + 1)))
    const total = [...soma.values()].reduce((a, b) => a + b, 0)
    for (const [tema, v] of [...soma].sort((a, b) => b[1] - a[1]).slice(0, 3)) {
      pistas.push({ tema, nome: M.dados.temas.find((t) => t.id === tema)?.nome ?? '', peso: +(v / total).toFixed(2) })
    }
  }
  return pistas
}

export function buscar(pergunta, caminho = 'reordenada') {
  const t0 = agora()
  const { notas } = calcular(pergunta, caminho)
  const ordem = ordenar(notas).slice(0, 10)
  const ms = agora() - t0
  return { lista: ordem.map((i) => ({ i, nota: notas[i] })), ms, pistas: explicar(pergunta, caminho, ordem, notas) }
}

/** Lugar da pergunta no mapa: centro dos cinco vizinhos por significado, o mais perto pesa mais. */
export function posicaoDaPergunta(pergunta) {
  const ordem = ordenar(M.significado.notas(pergunta)).slice(0, 5)
  const p = [0, 0, 0]
  let soma = 0
  ordem.forEach((i, k) => {
    const w = 1 / (k + 1)
    soma += w
    M.docs[i].p.forEach((v, e) => { p[e] += v * w })
  })
  return p.map((v) => v / soma)
}

// O que cada caminho pode olhar para decidir se recusa, igual ao motor.py.
const SINAIS_RECUSA = { palavra: [5, 7, 8], significado: [1], hibrida: [1, 5, 7, 8], reordenada: [1, 5, 6, 7, 8, 10, 11, 12] }

export function responder(pergunta, caminho = 'reordenada') {
  const { notas, pal, sig } = calcular(pergunta, caminho)
  const ordem = ordenar(notas), i = ordem[0]
  const x = sinais(pergunta, [i, ...ordem.slice(0, CANDIDATOS).filter((j) => j !== i)], pal, sig)[0]
  const r = M.modelo.recusa[caminho]
  let certeza = 1 / (1 + Math.exp(-(r.b + ponto(r.w, SINAIS_RECUSA[caminho].map((k) => x[k])))))
  const vazio = (v) => v.every((y) => y === 0)
  if (notas[i] === 0 || (caminho !== 'palavra' && caminho !== 'significado' && vazio(pal) && vazio(sig))) certeza = 0
  const d = M.docs[i]
  if (certeza < r.limiar) {
    return {
      i, valor: null, trecho: [0, 0], certeza, recusou: true, mesmoObjeto: d.repetido ?? 1,
      motivo: certeza === 0 ? 'Nenhuma palavra da pergunta está no arquivo.' : 'O contrato mais próximo fala de outra coisa.',
    }
  }
  return { i, valor: d.valor, trecho: d.onde, certeza, recusou: false, motivo: '', mesmoObjeto: d.repetido ?? 1 }
}

/**
 * Roda a prova ao vivo. Conta como certo o extrato da pergunta ou um com o mesmo objeto e o mesmo valor.
 * `exato1` conta só o próprio extrato. `base` 'A' (pelo assunto) ou 'B' (com nome ou número) filtra.
 */
export async function provar(caminho, grupo = 'prova', aoAndar, base) {
  const qs = M.perguntas[grupo].filter((q) => !base || q.base === base)
  let a1 = 0, a5 = 0, rr = 0, ex = 0, ms = 0
  const conta = (n) => ({ acerto1: a1 / n, acerto5: a5 / n, mrr: rr / n, exato1: ex / n, ms: ms / n, n })
  for (let k = 0; k < qs.length; k++) {
    const q = qs[k], t0 = agora()
    const ordem = ordenar(calcular(q.q, caminho).notas)
    ms += agora() - t0
    const pos = ordem.findIndex((i) => i === q.i || q.iguais?.includes(i))
    a1 += pos === 0; a5 += pos < 5; rr += 1 / (pos + 1); ex += ordem[0] === q.i
    if (aoAndar && (k % 20 === 19 || k === qs.length - 1)) {
      aoAndar((k + 1) / qs.length, conta(k + 1))
      await new Promise((r) => setTimeout(r, 0))
    }
  }
  return conta(qs.length)
}
