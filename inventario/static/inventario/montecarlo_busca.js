"use strict";
document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("mc-busca-remota");
  if (!form) return;
  const campo = document.getElementById("mc-busca-remota-termo");
  const lista = document.getElementById("mc-busca-remota-resultados");
  const status = document.getElementById("mc-busca-remota-status");
  const mais = document.getElementById("mc-busca-remota-mais");
  const ids = document.getElementById("incidencias-simuladas");
  let geracao = 0, controlador = null, termoAtual = "", proximo = null;
  const selecionados = () => ids.value.split(",").map(x => x.trim()).filter(Boolean);
  const atualizarBotoes = () => {
    lista.querySelectorAll("button").forEach(botao => {
      const ativo = selecionados().includes(botao.dataset.incidencia);
      botao.textContent = ativo ? "Remover do campo de IDs" : "Adicionar ao campo de IDs";
      botao.setAttribute("aria-pressed", String(ativo));
    });
  };
  const limpar = () => { lista.replaceChildren(); mais.hidden = true; proximo = null; };
  campo.addEventListener("input", () => {
    geracao++;
    controlador?.abort();
    limpar();
    status.textContent = "Termo alterado; faça uma nova busca.";
  });
  ids.addEventListener("input", atualizarBotoes);
  document.getElementById("reset-simulation").addEventListener("click", atualizarBotoes);
  const carregar = async (termo, cursor) => {
    const atual = ++geracao;
    controlador?.abort();
    controlador = new AbortController();
    mais.hidden = true;
    status.textContent = "Buscando incidências elegíveis…";
    const consulta = new URLSearchParams({q:termo});
    if (cursor) consulta.set("depois", cursor);
    try {
      const dados = await SauronHTTP.json(`${form.action}?${consulta}`, {signal:controlador.signal});
      if (atual !== geracao) return;
      if (!Array.isArray(dados.resultados) || (dados.proximo !== null && typeof dados.proximo !== "string")) throw new Error("Resposta de busca inválida.");
      lista.replaceChildren();
      for (const item of dados.resultados) {
        if (typeof item.id !== "string" || typeof item.ativo !== "string" || typeof item.cve !== "string") throw new Error("Resultado de busca inválido.");
        const linha = document.createElement("li"), texto = document.createElement("span"), botao = document.createElement("button");
        texto.textContent = `${item.id} · ${item.ativo} · ${item.cve} `;
        botao.type = "button";
        botao.dataset.incidencia = item.id;
        botao.addEventListener("click", () => {
          if (item.id.includes(",")) { status.textContent = "Este ID contém vírgula e não pode ser representado pelo campo manual."; return; }
          const atuais = selecionados();
          ids.value = (atuais.includes(item.id) ? atuais.filter(x => x !== item.id) : [...atuais, item.id]).join(", ");
          ids.dispatchEvent(new Event("input", {bubbles:true}));
          status.textContent = `Campo de IDs atualizado para ${item.id}; confira também as seleções por CVE e incidência.`;
        });
        linha.append(texto, botao);
        lista.append(linha);
      }
      proximo = dados.proximo;
      mais.hidden = !proximo;
      atualizarBotoes();
      status.textContent = `${dados.resultados.length} resultado(s) nesta página. ${proximo ? "Há mais resultados." : "Fim dos resultados."}`;
    } catch (erro) {
      if (atual !== geracao || erro.name === "AbortError") return;
      limpar();
      status.textContent = `Não foi possível buscar: ${erro.message}`;
    }
  };
  form.addEventListener("submit", evento => {
    evento.preventDefault();
    if (!form.reportValidity()) return;
    const termo = campo.value.trim();
    if (termo.length < 2 || termo.length > 100) { status.textContent = "Informe de 2 a 100 caracteres."; return; }
    termoAtual = termo;
    limpar();
    carregar(termoAtual, null);
  });
  mais.addEventListener("click", () => { if (proximo) carregar(termoAtual, proximo); });
});
