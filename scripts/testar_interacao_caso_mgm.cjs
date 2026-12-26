const assert = require('node:assert/strict');
const matematica = require('../inventario/static/inventario/caso_mgm_math.js');

function elemento(valor = '') {
  const ouvintes = {};
  return { value: valor, textContent: '', addEventListener: (nome, fn) => { (ouvintes[nome] ||= []).push(fn); },
    emitir: (nome, evento = {}) => (ouvintes[nome] || []).forEach(fn => fn(evento)) };
}
const contexto = {
  beginPath() {}, moveTo() {}, lineTo() {}, closePath() {}, stroke() {}, fill() {}, fillRect() {},
  clearRect() {}, setLineDash() {}, arc() {}, fillText() {}, measureText: texto => ({width: texto.length * 8}),
  createLinearGradient: () => ({addColorStop() {}}),
};
const tela = Object.assign(elemento(), {width: 900, height: 540, getContext: () => contexto,
  getBoundingClientRect: () => ({left: 0, top: 0, width: 900, height: 540}), setPointerCapture() {}});
const dados = {dias: [0, 30], reducoes: [0, 100], valores: [[100, 100], [0, 0]], p95: [[200, 200], [0, 0]],
  amostras_ordenadas: [0, 100, 200], selecionado: {dias: 10, reducao: 25}, limiar: 100,
  fixo: 1, media_referencia: 100, p5_referencia: 10, p95_referencia: 200};
const ids = {'caso-3d': tela, 'caso-3d-dados': {textContent: JSON.stringify(dados)},
  'caso-3d-rotacao': elemento('-25'), 'caso-3d-dias': elemento('10'), 'caso-3d-reducao': elemento('25'),
  'caso-3d-metrica': elemento('media'), 'caso-3d-leitura': elemento(), 'caso-3d-restaurar': elemento(),
  'caso-3d-dias-valor': elemento(), 'caso-3d-reducao-valor': elemento()};
global.window = {SauronMGM3D: matematica};
const documento = elemento();
global.document = Object.assign(documento, {getElementById: id => ids[id] || null, querySelectorAll: () => []});
require('../inventario/static/inventario/caso_mgm_3d.js');

const ponteiro = (x, y) => ({button: 0, isPrimary: true, pointerId: 1, clientX: x, clientY: y});
tela.emitir('pointerdown', ponteiro(450, 301.25));
tela.emitir('pointerup', ponteiro(450, 301.25));
assert.ok(Math.abs(Number(ids['caso-3d-dias'].value) - 15) < 1e-8);
assert.ok(Math.abs(Number(ids['caso-3d-reducao'].value) - 50) < 1e-8);
assert.match(ids['caso-3d-leitura'].textContent, /média US\$ 50 mi/);
const escolhido = ids['caso-3d-dias'].value;
tela.emitir('pointerdown', ponteiro(450, 301.25));
tela.emitir('pointermove', ponteiro(470, 301.25));
tela.emitir('pointerup', ponteiro(470, 301.25));
assert.equal(ids['caso-3d-dias'].value, escolhido);
assert.notEqual(Number(ids['caso-3d-rotacao'].value), -25);
tela.emitir('pointerdown', ponteiro(5, 5));
tela.emitir('pointerup', ponteiro(5, 5));
assert.equal(ids['caso-3d-dias'].value, escolhido);
ids['caso-3d-restaurar'].emitir('click');
assert.equal(ids['caso-3d-dias'].value, 10);
assert.equal(ids['caso-3d-reducao'].value, 25);
documento.emitir('sauron:superficie', {detail: {...dados, moeda:'R$', dias_base:30, fixo:0,
  selecionado:{dias:30, reducao:0}}, preventDefault() {}});
assert.equal(ids['caso-3d-dias'].value, 30);
assert.match(ids['caso-3d-leitura'].textContent, /média R\$ 100 mi/);
ids['caso-3d-reducao'].value = 50;
ids['caso-3d-reducao'].emitir('input');
assert.match(ids['caso-3d-leitura'].textContent, /média R\$ 50 mi/);
console.log('OK: clique, arrasto, restauração e atualização de inventário.');
