"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const elementos = new Map();
function elemento(id = "") {
  const eventos = {};
  return {id, eventos, children:[], dataset:{}, value:"", textContent:"", hidden:false, action:"/api/busca/",
    addEventListener:(nome, fn) => { (eventos[nome] ||= []).push(fn); },
    dispatchEvent: evento => { for (const fn of eventos[evento.type] || []) fn(evento); },
    setAttribute:() => {}, reportValidity:() => true,
    append(...nos) { this.children.push(...nos); }, replaceChildren(...nos) { this.children = nos; },
    querySelectorAll(seletor) { return seletor === "button" ? this.children.flatMap(linha => linha.children.filter(no => no.type === "button")) : []; }};
}
function no(id) { if (!elementos.has(id)) elementos.set(id, elemento(id)); return elementos.get(id); }
const chamadas = [];
let resposta = {resultados:[{id:"INC-001", ativo:"Servidor <teste>", cve:"CVE-2021-1111"}], proximo:"INC-001"};
const contexto = {document:{getElementById:no, createElement:() => elemento(),
  addEventListener:(nome, fn) => { if (nome === "DOMContentLoaded") fn(); }},
  SauronHTTP:{json:async url => { chamadas.push(url); return resposta; }},
  URLSearchParams, AbortController, Event:class { constructor(type) { this.type = type; } }};
vm.runInNewContext(fs.readFileSync("inventario/static/inventario/montecarlo_busca.js", "utf8"), contexto);
const campo = no("mc-busca-remota-termo"), form = no("mc-busca-remota"), ids = no("incidencias-simuladas");
const status = no("mc-busca-remota-status"), lista = no("mc-busca-remota-resultados"), mais = no("mc-busca-remota-mais");
const acionar = (obj, evento) => obj.dispatchEvent({type:evento, preventDefault(){}});
const aguardar = () => new Promise(resolve => setImmediate(resolve));
(async () => {
  campo.value = "INC";
  acionar(form, "submit");
  await aguardar();
  assert.equal(lista.children.length, 1);
  assert.equal(lista.children[0].children[0].textContent, "INC-001 · Servidor <teste> · CVE-2021-1111 ");
  const botao = lista.children[0].children[1];
  acionar(botao, "click");
  assert.equal(ids.value, "INC-001");
  assert.equal(botao.textContent, "Remover do campo de IDs");
  assert.equal(mais.hidden, false);
  resposta = {resultados:[{id:"INC-002", ativo:"Outro", cve:"CVE-2021-2222"}], proximo:null};
  acionar(mais, "click");
  await aguardar();
  assert.match(chamadas[1], /depois=INC-001/);
  assert.equal(ids.value, "INC-001");
  assert.equal(mais.hidden, true);
  acionar(lista.children[0].children[1], "click");
  assert.equal(ids.value, "INC-001, INC-002");
  campo.value = "nova";
  acionar(campo, "input");
  assert.equal(lista.children.length, 0);
  assert.equal(ids.value, "INC-001, INC-002");
  assert.match(status.textContent, /nova busca/);
  console.log("OK: busca paginada, seleção preservada e renderização textual.");
})().catch(erro => { console.error(erro); process.exitCode = 1; });
