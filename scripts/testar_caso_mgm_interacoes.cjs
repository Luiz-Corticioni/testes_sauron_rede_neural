const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const matematica = require('../inventario/static/inventario/caso_mgm_math.js');

function elemento() {
  return {
    value: '', textContent: '', listeners: {}, dataset: {}, atributos: {},
    addEventListener(tipo, funcao) { (this.listeners[tipo] ??= []).push(funcao); },
    setAttribute(nome, valor) { this.atributos[nome] = valor; },
    replaceChildren(...filhos) { this.filhos = filhos; },
    disparar(tipo, evento = {}) { for (const funcao of this.listeners[tipo] || []) funcao(evento); },
  };
}

function contexto(textos) {
  return new Proxy({
    fillText(texto) { textos.push(texto); },
    measureText(texto) { return { width: texto.length * 8 }; },
    createLinearGradient() { return { addColorStop() {} }; },
  }, { get(obj, chave) { return chave in obj ? obj[chave] : () => {}; } });
}

const nomes = ['rotacao', 'dias', 'reducao', 'metrica', 'leitura', 'restaurar', 'dias-valor',
  'reducao-valor', 'distribuicao', 'distribuicao-resumo', 'distribuicao-tabela', 'contornos', 'renderizador', 'limiar'];
const elementos = Object.fromEntries(nomes.map(nome => [`caso-3d-${nome}`, elemento()]));
const textosGrafico = [];
const textosCena = [];
elementos['caso-3d'] = Object.assign(elemento(), { width: 900, height: 540, getContext: () => contexto(textosCena) });
elementos['caso-3d-distribuicao'].getContext = () => contexto(textosGrafico);
const botoes = ['isometrica', 'topo', 'perfil'].map(nome => Object.assign(elemento(), { dataset: { camera: nome } }));
const ouvintes = {};
const document = {
  getElementById: nome => elementos[nome] || null,
  querySelectorAll: () => botoes,
  addEventListener: (tipo, funcao) => { ouvintes[tipo] = funcao; },
  createElement: elemento,
};
const codigo = fs.readFileSync(path.join(__dirname, '../inventario/static/inventario/caso_mgm_3d.js'), 'utf8');
vm.runInNewContext(codigo, { document, window: { SauronMGM3D: matematica }, Intl, Math,
  fetch() { throw new Error('Interação não deve chamar a rede.'); } });
elementos['caso-3d-restaurar'].disparar('click');
elementos['caso-3d-dias'].disparar('input');

function superficie(moeda) {
  return { moeda, fixo: 0, dias_base: 30, dias: [0, 30], reducoes: [0, 100],
    valores: [[0, 2], [0, 0]], p95: [[0, 3], [0, 0]],
    media_referencia: 2, p5_referencia: 0, p95_referencia: 3,
    amostras_ordenadas: [0, 1, 2, 3], limiar: 3, selecionado: { dias: 30, reducao: 0 } };
}

const dados = superficie('R$');
const amostras = [...dados.amostras_ordenadas];
let aceito = false;
ouvintes['sauron:superficie']({ detail: dados, preventDefault() { aceito = true; } });
assert.equal(aceito, true);
assert(textosGrafico.includes('R$ 0 mi'));
assert(textosGrafico.includes('R$ 3 mi'));
assert(!textosGrafico.includes('US$ 0 mi'));
assert.match(elementos['caso-3d-leitura'].textContent, /média R\$ 2 mi/);
elementos['caso-3d-reducao'].value = '50';
elementos['caso-3d-reducao'].disparar('input');
assert.match(elementos['caso-3d-leitura'].textContent, /média R\$ 1 mi/);
elementos['caso-3d-dias'].value = '15';
elementos['caso-3d-dias'].disparar('input');
assert.match(elementos['caso-3d-leitura'].textContent, /média R\$ 0,5 mi/);
textosCena.length = 0;
elementos['caso-3d-metrica'].value = 'p95';
elementos['caso-3d-metrica'].disparar('input');
assert(textosCena.includes('PERDA · P95'));
botoes[1].disparar('click');
assert.equal(botoes[1].atributos['aria-pressed'], 'true');
elementos['caso-3d-restaurar'].disparar('click');
assert.equal(elementos['caso-3d-reducao'].value, 0);
assert.equal(elementos['caso-3d-dias'].value, 30);
assert.equal(elementos['caso-3d-metrica'].value, 'media');
assert.equal(botoes[0].atributos['aria-pressed'], 'true');
assert.deepEqual(dados.amostras_ordenadas, amostras);
textosGrafico.length = 0;
ouvintes['sauron:superficie']({ detail: superficie('US$'), preventDefault() {} });
assert(textosGrafico.includes('US$ 0 mi'));
assert(textosGrafico.includes('US$ 3 mi'));
for (const invalido of [undefined, {...dados, dias: []}, {...dados, p95: [[0]]},
  {...dados, dias: [0, 10]}, {...dados, amostras_ordenadas: [2, 1]},
  {...dados, media_referencia: NaN}, {...dados, p5_referencia: 4}]) {
  aceito = false;
  ouvintes['sauron:superficie']({detail: invalido, preventDefault() { aceito = true; }});
  assert.equal(aceito, false);
}
console.log('OK: controles, amostras existentes e unidades do laboratório visual.');
