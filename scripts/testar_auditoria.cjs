'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

async function verificar(resultado, erro) {
  let clicar;
  const botao = {disabled: false, addEventListener: (_, fn) => { clicar = fn; }};
  const saida = {textContent: ''};
  const ambiente = {
    document: {addEventListener: (_, fn) => fn(), getElementById: id => id === 'verify-audit' ? botao : saida},
    SauronHTTP: {json: async () => { if (erro) throw new Error('Falha de conexão'); return resultado; }},
  };
  vm.runInNewContext(fs.readFileSync('inventario/static/inventario/auditoria.js', 'utf8'), ambiente);
  await clicar();
  assert.equal(botao.disabled, false);
  return saida.textContent;
}

(async () => {
  assert.match(await verificar({integra: true, verificados: 3, ancora: 'válida'}), /Âncora local válida.*trecho anterior.*cópia independente/);
  assert.match(await verificar({integra: true, verificados: 3, ancora: 'ausente'}), /Âncora local ausente/);
  assert.match(await verificar({integra: true, verificados: 3}), /Estado da âncora indisponível/);
  assert.match(await verificar({integra: false, primeiro_elo_quebrado: 4}), /Integridade rompida no elo 4/);
  const divergente = await verificar({integra: false, primeiro_elo_quebrado: null, ancora: 'truncamento ou divergência de âncora'});
  assert.match(divergente, /Verificação da âncora não passou.*divergência/);
  assert.doesNotMatch(divergente, /elo null/);
  assert.match(await verificar(null, true), /Falha de conexão/);
  console.log('OK: estados da cadeia e da âncora, falha de conexão e retorno do botão.');
})().catch(erro => { console.error(erro); process.exitCode = 1; });
