const assert = require('node:assert/strict');
const { criarRenderer } = require('../inventario/static/inventario/caso_mgm_gl.js');

assert.equal(criarRenderer({createElement: () => ({getContext: () => null})}), null);
assert.equal(criarRenderer({createElement: () => { throw Error('sem canvas'); }}), null);

let compilado = true, perdeu = false, enviado = null, quantidade = 0, callback = null;
const gl = {VERTEX_SHADER: 1, FRAGMENT_SHADER: 2, COMPILE_STATUS: 3, LINK_STATUS: 4, DEPTH_TEST: 5,
  COLOR_BUFFER_BIT: 8, DEPTH_BUFFER_BIT: 16, ARRAY_BUFFER: 17, DYNAMIC_DRAW: 18, FLOAT: 19, TRIANGLES: 20, NO_ERROR: 0,
  createShader: () => ({}), shaderSource() {}, compileShader() {}, getShaderParameter: () => compilado, deleteShader() {},
  createProgram: () => ({}), attachShader() {}, linkProgram() {}, getProgramParameter: () => true, deleteProgram() {},
  createBuffer: () => ({}), deleteBuffer() {}, getAttribLocation: (_, campo) => ({posicao: 0, cor: 1, luz: 2})[campo],
  isContextLost: () => perdeu, viewport() {}, clearColor() {}, enable() {}, clear() {}, useProgram() {}, bindBuffer() {},
  bufferData: (_, dados) => { enviado = dados; }, enableVertexAttribArray() {}, vertexAttribPointer() {},
  drawArrays: (_, __, n) => { quantidade = n; }, getError: () => 0};
const canvas = {getContext: () => gl, addEventListener: (_, fn) => { callback = fn; }};
const documento = {createElement: () => canvas};
compilado = false;
assert.equal(criarRenderer(documento), null);
compilado = true;
let notificado = false;
const renderer = criarRenderer(documento, () => { notificado = true; });
const p = (x, y, dias, reducao) => ({x, y, profundidade: 0, dias, reducao});
const celula = {rgb: [100, 150, 200], pontos: [p(0, 0, 0, 0), p(900, 0, 30, 0), p(900, 540, 30, 100), p(0, 540, 0, 100)]};
assert.equal(renderer.renderizar([celula], 100, 200, .2), true);
assert.equal(quantidade, 6);
assert.equal(enviado.length, 42);
assert.equal(enviado[0], -1);
assert.equal(enviado[1], 1);
assert.ok([...enviado].every(Number.isFinite));
perdeu = true;
callback();
assert.equal(notificado, true);
assert.equal(renderer.renderizar([celula], 100, 200, .2), false);
console.log('OK: WebGL opcional, dados da malha e fallback por perda de contexto.');
