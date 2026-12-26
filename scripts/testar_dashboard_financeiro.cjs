"use strict";
// Exercita os eventos reais do painel sem navegador, rede ou dados de clientes.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const {TextDecoder, TextEncoder} = require("node:util");
const elementos = new Map();
function no(id) {
  if (!elementos.has(id)) {
    const eventos = {};
    elementos.set(id, {id, eventos, textContent:"", disabled:false, dataset:{}, value:"",
      elements:{}, addEventListener: (evento, fn) => { eventos[evento] = fn; },
      reportValidity: () => true, replaceChildren: () => {}, append: () => {},
      setAttribute: () => {}, querySelectorAll: () => [], querySelector: seletor => no(id + seletor)});
  }
  return elementos.get(id);
}
const parametros = no("mc-parametros"), laboratorio = no("simulacao-montecarlo"), contexto = no("mc-contexto");
parametros.elements = {A_min:{value:""}, A_moda:{value:""}, A_max:{value:""}};
parametros.dados = {C_min:"1", C_moda:"2", C_max:"3", I_min:"1", I_moda:"2", I_max:"3",
  A_min:"1", A_moda:"2", A_max:"3", n:"100", seed:"42", teto:"", exposicao_internet:"1", exposicao_interna:"1"};
laboratorio.elements = {incidencias:no("incidencias")};
contexto.dados = {custo_hora:"1000", recuperacao:"2000", horas_min:"4", horas_moda:"8", horas_max:"24"};
let temporizador, resposta, corpoEnviado, historicoResposta, contador = 0, falhaGravacao = false, tentativasGravacao = 0, rendererDisponivel = true;
const abrirHistorico = no("abrir-historico");
abrirHistorico.dataset = {url:"/historico", id:"17"};
const ambiente = {
  CustomEvent: class { constructor(type, options) { this.type = type; this.detail = options.detail; this.defaultPrevented = false; }
    preventDefault() { this.defaultPrevented = true; } },
  document: {dispatchEvent: evento => { ambiente.ultimoEvento = evento; if (rendererDisponivel && evento.detail) evento.preventDefault(); }, addEventListener: (evento, fn) => { if (evento === "DOMContentLoaded") fn(); }, getElementById:no,
    querySelectorAll: seletor => seletor === ".mc-ab-carregar" ? [abrirHistorico] : [],
    createElement: () => no(`criado-${contador++}`), createElementNS: () => no(`criado-${contador++}`),
    createDocumentFragment: () => no(`criado-${contador++}`)},
  FormData: class { constructor(form) { this.form = form; } get(chave) { return this.form.dados[chave]; } },
  Intl, Number, Object, Math, String, Array, TextEncoder, TextDecoder,
  setTimeout: fn => { temporizador = fn; return 1; }, clearTimeout: () => {}, AbortController: class {abort() {}},
  SauronHTTP: {json: async (url, opcoes) => {
    if (url === "/historico") return await historicoResposta;
    corpoEnviado = JSON.parse(opcoes.body);
    if (url === "/guardar-comparacao") {
      tentativasGravacao++;
      if (falhaGravacao) throw new Error("Conexão interrompida");
      return {id:17};
    }
    return {...resposta, parametros:corpoEnviado};
  }},
};
vm.runInNewContext(fs.readFileSync("inventario/static/inventario/montecarlo.js", "utf8"), ambiente);
no("mc-ab-guardar").dataset.url = "/guardar-comparacao";
const opcaoCve = {textContent:"CVE-2021-44228 · INC-0001", hidden:false, input:{value:"CVE-2021-44228", checked:true}};
const opcaoInc = {textContent:"INC-0001 · servidor azul", hidden:false, input:{value:"INC-0001", checked:true}};
for (const opcao of [opcaoCve, opcaoInc]) opcao.querySelector = () => opcao.input;
for (const [id, opcao] of [["mc-selecao", opcaoCve], ["mc-selecao-incidencias", opcaoInc]]) {
  no(id).querySelectorAll = seletor => seletor === ".mc-opcao" ? [opcao] :
    seletor === "input:checked" ? (opcao.input.checked ? [opcao.input] : []) : [opcao.input];
}
no("mc-busca-correcoes").value = "servidor";
no("mc-busca-correcoes").eventos.input();
assert.equal(opcaoCve.hidden, true);
assert.equal(opcaoInc.hidden, false);
assert.equal(opcaoCve.input.checked, true);
assert.match(no("mc-busca-status").textContent, /1 opção.*2 selecionada/);
laboratorio.elements.incidencias.value = "INC-0001, INC-0002";
const submeter = () => contexto.eventos.submit({preventDefault(){}});
submeter();
assert.equal(no("mc-contexto-aplicar").disabled, false);
assert.match(no("mc-contexto-resultado").textContent, /6\.000/);
assert.match(no("mc-contexto-resultado").textContent, /10\.000/);
assert.match(no("mc-contexto-resultado").textContent, /26\.000/);
no("mc-contexto-aplicar").eventos.click();
assert.deepEqual([parametros.elements.A_min.value,parametros.elements.A_moda.value,parametros.elements.A_max.value], [6000,10000,26000]);
contexto.dados.horas_max = "7";
contexto.eventos.input();
assert.equal(no("mc-contexto-aplicar").disabled, true);
submeter();
assert.equal(no("mc-contexto-aplicar").disabled, true);
assert.match(no("mc-contexto-resultado").textContent, /mínima/);
no("mc-contexto-aplicar").eventos.click();
assert.deepEqual([parametros.elements.A_min.value,parametros.elements.A_moda.value,parametros.elements.A_max.value], [6000,10000,26000]);
contexto.dados = {custo_hora:"1000000000000000",recuperacao:"0",horas_min:"1",horas_moda:"2",horas_max:"3"};
submeter();
assert.equal(no("mc-contexto-aplicar").disabled, true);
(async () => {
  const resumo = {media:12000, P5:0, P50:0, P90:10000, P95:20000, P99:40000, probabilidade_perda:.2};
  resposta = {horizonte_dias:30, disponivel:true, antes:resumo, depois:resumo, ganho_media:1000,
    assinatura_base:"a".repeat(64), versao_dados:"c".repeat(64), versao_modelo:"sauron.montecarlo/30d-v1",
    excedencia:[{perda:0, probabilidade:.2, probabilidade_depois:.1}],
    histograma:[{minimo:0,maximo:10000,atual:80,depois:90},{minimo:10000,maximo:20000,atual:20,depois:10}],
    modo_demonstracao:true, contribuicoes:[], entradas:[], superficie_visual:{teste:true},
    hipotese_epss:"hipótese", escopo:"escopo", n:100, seed:42, quantidade_ativos:1, quantidade_incidencias:1,
    qualidade_dados:{score:null, aviso:"Não mede risco.", componentes:[{nome:"EPSS",percentual:100,origem:"teste"}]}};
  // A captura não deve duplicar ou serializar o payload volumoso da superfície.
  resposta.superficie_visual.marcador = 1n;
  await temporizador();
  assert.deepEqual(corpoEnviado.cves_corrigidas, ["CVE-2021-44228"]);
  assert.deepEqual(corpoEnviado.incidencias_corrigidas, ["INC-0001", "INC-0002"]);
  assert.equal(ambiente.ultimoEvento.type, "sauron:superficie");
  assert.equal(ambiente.ultimoEvento.detail.teste, true);
  assert.equal(no("mc-3d-conteudo").hidden, false);
  rendererDisponivel = false;
  parametros.eventos.submit({preventDefault(){}});
  await temporizador();
  assert.equal(no("mc-3d-conteudo").hidden, true);
  assert.match(no("mc-3d-status").textContent, /indisponível ou incompatível/);
  assert.match(no("mc-kpi-media").textContent, /12\.000/);
  rendererDisponivel = true;
  const superficieOriginal = resposta.superficie_visual;
  resposta = {...resposta, superficie_visual: undefined};
  parametros.eventos.submit({preventDefault(){}});
  await temporizador();
  assert.equal(no("mc-3d-conteudo").hidden, true);
  assert.match(no("mc-3d-status").textContent, /indisponível ou incompatível/);
  resposta = {...resposta, superficie_visual: superficieOriginal};
  parametros.eventos.submit({preventDefault(){}});
  await temporizador();
  assert.equal(no("mc-3d-conteudo").hidden, false);
  assert.match(no("mc-kpi-media").textContent, /12\.000/);
  assert.match(no("mc-kpi-p95").textContent, /20\.000/);
  assert.match(no("mc-kpi-perda").textContent, /20%/);
  assert.match(no("mc-status").textContent, /DEMONSTRAÇÃO.*EPSS não utilizado/);
  assert.match(no("mc-qualidade").textContent, /índice indisponível.*EPSS: 100%/);
  assert.equal(no("mc-ab-capturar-a").disabled, false);
  no("mc-ab-capturar-a").eventos.click();
  assert.match(no("mc-ab-escolhas").textContent, /CVE-2021-44228/);
  opcaoCve.input.checked = false;
  no("mc-selecao").eventos.change();
  assert.equal(no("mc-ab-capturar-b").disabled, true);
  no("mc-ab-capturar-b").eventos.click();
  assert.match(no("mc-ab-status").textContent, /Capture duas/);
  resposta = {...resposta, depois:{...resumo, media:8000}};
  await temporizador();
  no("mc-ab-capturar-b").eventos.click();
  assert.equal(no("mc-ab-resultado").hidden, false);
  assert.match(no("mc-ab-status").textContent, /Opções comparáveis/);
  await no("mc-ab-guardar").eventos.click();
  assert.equal(corpoEnviado.assinatura_base, "a".repeat(64));
  assert.deepEqual(corpoEnviado.A.cves_corrigidas, ["CVE-2021-44228"]);
  assert.deepEqual(corpoEnviado.B.cves_corrigidas, []);
  assert.match(no("mc-ab-guardar-status").textContent, /#17 guardada/);
  falhaGravacao = true;
  await no("mc-ab-guardar").eventos.click();
  assert.equal(no("mc-ab-guardar").disabled, true);
  assert.match(no("mc-ab-guardar-status").textContent, /pode ter sido concluída.*verifique o histórico/);
  await no("mc-ab-guardar").eventos.click();
  assert.equal(tentativasGravacao, 2);
  falhaGravacao = false;
  no("mc-ab-capturar-a").eventos.click();
  assert.match(no("mc-ab-status").textContent, /Capture duas/);
  no("mc-ab-capturar-b").eventos.click();
  const aHistorico = {...resposta, parametros:{...corpoEnviado.A, modo_demonstracao:true}};
  const bHistorico = {...resposta, parametros:{...corpoEnviado.B, modo_demonstracao:true}};
  historicoResposta = {documento:{formato:"sauron.comparacao-montecarlo/1", alternativas:{A:aHistorico, B:bHistorico}}};
  await abrirHistorico.eventos.click();
  assert.match(no("mc-ab-status").textContent, /DEMONSTRAÇÃO.*histórica #17.*não reflete/);
  assert.equal(no("mc-ab-guardar").disabled, true);
  historicoResposta = {documento:{formato:"desconhecido"}};
  await abrirHistorico.eventos.click();
  assert.match(no("mc-ab-guardar-status").textContent, /incompatível ou incompleto/);
  no("mc-ab-capturar-a").eventos.click();
  assert.match(no("mc-ab-status").textContent, /Capture duas/);
  let resolverHistorico;
  historicoResposta = new Promise(resolve => {resolverHistorico = resolve;});
  const aberturaPendente = abrirHistorico.eventos.click();
  no("mc-ab-limpar").eventos.click();
  resolverHistorico({documento:{formato:"sauron.comparacao-montecarlo/1", alternativas:{A:aHistorico, B:bHistorico}}});
  await aberturaPendente;
  assert.match(no("mc-ab-status").textContent, /Capture duas/);
  no("mc-ab-capturar-a").eventos.click();
  resposta = {...resposta, versao_dados:"d".repeat(64)};
  parametros.eventos.submit({preventDefault(){}});
  await temporizador();
  no("mc-ab-capturar-b").eventos.click();
  assert.equal(no("mc-ab-resultado").hidden, true);
  assert.match(no("mc-ab-status").textContent, /Opções incompatíveis/);
  resposta = {...resposta, versao_dados:"c".repeat(64), antes:{...resumo, media:13000}};
  parametros.eventos.submit({preventDefault(){}});
  await temporizador();
  no("mc-ab-capturar-b").eventos.click();
  assert.equal(no("mc-ab-resultado").hidden, true);
  resposta = {...resposta, antes:resumo};
  resposta = {...resposta, assinatura_base:"b".repeat(64)};
  parametros.eventos.submit({preventDefault(){}});
  await temporizador();
  no("mc-ab-capturar-b").eventos.click();
  assert.equal(no("mc-ab-resultado").hidden, true);
  assert.match(no("mc-ab-status").textContent, /Opções incompatíveis/);
  no("mc-ab-limpar").eventos.click();
  assert.match(no("mc-ab-status").textContent, /Capture duas/);
  resposta = {...resposta, quantidade_incidencias:0};
  parametros.eventos.submit({preventDefault(){}});
  await temporizador();
  assert.equal(no("mc-kpi-media").textContent, "—");
  assert.match(no("mc-status").textContent, /não demonstra ausência de risco/);
  resposta = {horizonte_dias:30, disponivel:false, aviso:"EPSS ausente", pendencias_total:1,
    pendencias:[{ativo:"A", cve:"CVE", motivo:"sem observação"}], pendencias_limitadas:false};
  parametros.eventos.submit({preventDefault(){}});
  await temporizador();
  assert.equal(no("mc-kpi-media").textContent, "—");
  assert.match(no("mc-status").textContent, /EPSS ausente/);
  assert.equal(no("mc-3d-conteudo").hidden, true);
  console.log("OK: cálculo, aplicação explícita, limites, resumo, inventário vazio e EPSS ausente.");
})().catch(erro => { console.error(erro); process.exitCode = 1; });
