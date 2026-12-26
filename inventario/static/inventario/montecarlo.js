"use strict";
document.addEventListener("DOMContentLoaded", () => {
  const painel = document.getElementById("mc-painel");
  if (!painel) return;
  const porId = id => document.getElementById(id);
  const parametros = porId("mc-parametros"), laboratorio = porId("simulacao-montecarlo");
  const status = porId("mc-status"), saida = laboratorio.querySelector("#resultado-simulacao");
  const selecao = porId("mc-selecao");
  const selecaoIncidencias = porId("mc-selecao-incidencias"), buscaCorrecoes = porId("mc-busca-correcoes");
  const buscaStatus = porId("mc-busca-status");
  const filtrarCorrecoes = () => {
    const termo = buscaCorrecoes.value.trim().toLocaleLowerCase("pt-BR");
    let exibidas = 0, selecionadas = 0;
    for (const grupo of [selecao, selecaoIncidencias]) {
      for (const opcao of grupo.querySelectorAll(".mc-opcao")) {
        opcao.hidden = !opcao.textContent.toLocaleLowerCase("pt-BR").includes(termo);
        if (!opcao.hidden) exibidas++;
        if (opcao.querySelector("input").checked) selecionadas++;
      }
    }
    buscaStatus.textContent = `${exibidas} opção(ões) visível(is); ${selecionadas} selecionada(s), inclusive ocultas pela busca.`;
  };
  buscaCorrecoes.addEventListener("input", filtrarCorrecoes);
  const modoDemo = porId("mc-modo-demo");
  const moeda = v => new Intl.NumberFormat("pt-BR", {style:"currency", currency:"BRL", maximumFractionDigits:0}).format(v);
  const moedaEixo = v => new Intl.NumberFormat("pt-BR", {style:"currency", currency:"BRL", notation:"compact", maximumFractionDigits:1}).format(v);
  const percentual = v => new Intl.NumberFormat("pt-BR", {style:"percent", maximumFractionDigits:1}).format(v);
  const numero = v => new Intl.NumberFormat("pt-BR").format(v);
  const contexto = porId("mc-contexto"), aplicarContexto = porId("mc-contexto-aplicar");
  const resultadoContexto = porId("mc-contexto-resultado");
  let faixaContexto = null;
  contexto.addEventListener("input", () => {
    faixaContexto = null;
    aplicarContexto.disabled = true;
    resultadoContexto.textContent = "Valores alterados; estime novamente antes de aplicar.";
  });
  contexto.addEventListener("submit", e => {
    e.preventDefault();
    faixaContexto = null;
    aplicarContexto.disabled = true;
    if (!contexto.reportValidity()) return;
    const campos = new FormData(contexto), valor = nome => Number(campos.get(nome));
    const hora = valor("custo_hora"), recuperacao = valor("recuperacao");
    const horas = ["horas_min", "horas_moda", "horas_max"].map(valor);
    const faixa = horas.map(h => h * hora + recuperacao);
    if (![hora, recuperacao, ...horas, ...faixa].every(Number.isFinite) ||
        !(horas[0] < horas[1] && horas[1] < horas[2]) ||
        !(faixa[0] < faixa[1] && faixa[1] < faixa[2]) || faixa[2] > 1e15) {
      resultadoContexto.textContent = "Informe custo por hora maior que zero, durações mínima < mais provável < máxima e valores dentro dos limites.";
      return;
    }
    faixaContexto = faixa;
    resultadoContexto.textContent = `Por incidente: mínimo ${moeda(faixa[0])}; mais provável ${moeda(faixa[1])}; máximo ${moeda(faixa[2])}. Confira as premissas antes de aplicar.`;
    aplicarContexto.disabled = false;
  });
  aplicarContexto.addEventListener("click", () => {
    if (!faixaContexto) return;
    ["A_min", "A_moda", "A_max"].forEach((nome, i) => { parametros.elements[nome].value = faixaContexto[i]; });
    resultadoContexto.textContent += " Faixa aplicada à disponibilidade para a simulação atual.";
    agendar(true);
  });
  let geracao = 0, temporizador, controlador;
  const svgNo = (nome, atributos = {}, texto) => {
    const no = document.createElementNS("http://www.w3.org/2000/svg", nome);
    Object.entries(atributos).forEach(([k, v]) => no.setAttribute(k, String(v)));
    if (texto !== undefined) no.textContent = texto;
    return no;
  };
  const tabela = (id, linhas) => {
    const fragmento = document.createDocumentFragment();
    linhas.forEach(linha => {
      const tr = document.createElement("tr");
      linha.forEach((valor, i) => {
        const celula = document.createElement(i === 0 ? "th" : "td");
        if (i === 0) celula.scope = "row";
        celula.textContent = valor;
        tr.append(celula);
      });
      fragmento.append(tr);
    });
    porId(id).replaceChildren(fragmento);
  };
  let resultadoAtual = null;
  const alternativas = {A:null, B:null};
  const guardarComparacao = porId("mc-ab-guardar"), guardarStatus = porId("mc-ab-guardar-status");
  let gravando = false, gravacaoIncerta = false, historico = null, geracaoComparacao = 0;
  const descreverAlternativa = (nome, r) => {
    if (!r) return `${nome}: ainda não capturada`;
    const p = r.parametros;
    return `${nome}: CVEs ${p.cves_corrigidas.join(", ") || "nenhuma"}; incidências ${p.incidencias_corrigidas.join(", ") || "nenhuma"}`;
  };
  const quadro = (rotulo, maxY, textoY, rotulosX) => {
    const svg = svgNo("svg", {viewBox:"0 0 960 360", role:"img", "aria-label":rotulo});
    svg.append(svgNo("title", {}, rotulo));
    const x = i => 140 + i / Math.max(1, rotulosX.length-1) * 780;
    const y = v => 292 - (v / (maxY || 1)) * 250;
    for (let i=0; i<=4; i++) {
      const valor = maxY*i/4;
      svg.append(svgNo("line", {x1:140, y1:y(valor), x2:920, y2:y(valor), class:"mc-grade"}));
      svg.append(svgNo("text", {x:130, y:y(valor)+4, "text-anchor":"end"}, textoY(valor)));
    }
    rotulosX.forEach((texto, i) => svg.append(svgNo("text", {x:x(i), y:320, "text-anchor":"middle"}, texto)));
    return {svg, x, y};
  };
  const alternativasCompativeis = (a, b) => {
    const limitesIguais = a.excedencia.length === b.excedencia.length &&
      a.excedencia.every((item, i) => item.perda === b.excedencia[i].perda);
    const parametrosComuns = ["n", "seed", "teto", "exposicao_internet", "exposicao_interna", "modo_demonstracao", "custos"];
    return a.assinatura_base === b.assinatura_base && a.versao_dados === b.versao_dados && a.n === b.n && a.seed === b.seed &&
        a.versao_modelo === b.versao_modelo && a.horizonte_dias === b.horizonte_dias &&
        parametrosComuns.every(k => JSON.stringify(a.parametros[k]) === JSON.stringify(b.parametros[k])) &&
        JSON.stringify(a.antes) === JSON.stringify(b.antes) && limitesIguais;
  };
  const mostrarAlternativas = () => {
    const a = alternativas.A, b = alternativas.B, destino = porId("mc-ab-resultado");
    destino.hidden = true;
    if (guardarComparacao) guardarComparacao.disabled = true;
    porId("mc-ab-escolhas").textContent = `${descreverAlternativa("A", a)} · ${descreverAlternativa("B", b)}`;
    if (!a || !b) { porId("mc-ab-status").textContent = "Capture duas opções calculadas para comparar."; return; }
    if (!alternativasCompativeis(a, b)) {
      porId("mc-ab-status").textContent = "Opções incompatíveis: a base ou os parâmetros mudaram. Recalcule e capture novamente as duas opções.";
      return;
    }
    const medidas = [["Perda média", "media"], ["P50", "P50"], ["P90", "P90"], ["P95", "P95"], ["P99", "P99"]];
    tabela("mc-ab-tabela", medidas.map(([nome, campo]) => [nome, moeda(a.antes[campo]), moeda(a.depois[campo]), moeda(b.depois[campo])]));
    tabela("mc-ab-excedencia-tabela", a.excedencia.map((p, i) => [moeda(p.perda), percentual(p.probabilidade_depois), percentual(b.excedencia[i].probabilidade_depois)]));
    const maximo = Math.max(1, ...a.excedencia.map(p => p.perda));
    const q = quadro("Frequência de perdas acima do valor: opções A e B. Valores exatos na tabela.", 1, percentual,
      Array.from({length:5}, (_, i) => moedaEixo(maximo*i/4)));
    for (const [opcao, classe] of [[a, "mc-linha"], [b, "mc-linha-depois"]]) {
      const d = opcao.excedencia.map((p, i) => `${i ? "L" : "M"}${140+p.perda/maximo*780},${q.y(p.probabilidade_depois)}`).join(" ");
      q.svg.append(svgNo("path", {d, class:classe}));
    }
    porId("mc-ab-grafico").replaceChildren(q.svg);
    const origem = historico === null ? "Opções comparáveis na base capturada" :
      `Comparação histórica #${historico}: não reflete necessariamente o inventário atual`;
    const demonstracao = a.parametros.modo_demonstracao ? "DEMONSTRAÇÃO · EPSS não utilizado · " : "";
    porId("mc-ab-status").textContent = `${demonstracao}${origem} · ${numero(a.n)} amostras · semente ${a.seed} · horizonte ${a.horizonte_dias} dias.`;
    destino.hidden = false;
    if (guardarComparacao && !gravando && !gravacaoIncerta && historico === null) guardarComparacao.disabled = false;
  };
  const alternativaHistoricaValida = r => {
    if (!r || !/^[0-9a-f]{64}$/.test(r.assinatura_base || "") || !/^[0-9a-f]{64}$/.test(r.versao_dados || "") ||
        typeof r.versao_modelo !== "string" || r.horizonte_dias !== 30 || !Number.isInteger(r.n) ||
        r.n < 100 || r.n > 100000 || !Number.isInteger(r.seed) || r.seed < 0 || r.seed > 4294967295 || !r.parametros ||
        r.parametros.n !== r.n || r.parametros.seed !== r.seed || typeof r.parametros.modo_demonstracao !== "boolean") return false;
    const p = r.parametros, custoValido = v => Number.isFinite(v) && v >= 0 && v <= 1e15;
    if (![p.exposicao_interna, p.exposicao_internet].every(v => Number.isFinite(v) && v >= 0 && v <= 1) ||
        !(p.teto === null || custoValido(p.teto)) || !p.custos || typeof p.custos !== "object" ||
        !["C", "I", "A"].every(k => custoValido(p.custos[k]) ||
          (Array.isArray(p.custos[k]) && p.custos[k].length === 3 && p.custos[k].every(custoValido) &&
           p.custos[k][0] < p.custos[k][1] && p.custos[k][1] < p.custos[k][2]))) return false;
    for (const campo of ["cves_corrigidas", "incidencias_corrigidas"]) {
      if (!Array.isArray(r.parametros[campo]) || r.parametros[campo].length > 10000 ||
          !r.parametros[campo].every(v => typeof v === "string" && v.length > 0 && v.length <= 60)) return false;
    }
    for (const resumo of [r.antes, r.depois]) {
      if (!resumo || !["media", "P50", "P90", "P95", "P99"].every(k => Number.isFinite(resumo[k]) && resumo[k] >= 0)) return false;
    }
    return Array.isArray(r.excedencia) && r.excedencia.length > 0 && r.excedencia.length <= 1000 &&
      r.excedencia.every((p, i) => p && Number.isFinite(p.perda) && p.perda >= 0 &&
        Number.isFinite(p.probabilidade_depois) && p.probabilidade_depois >= 0 && p.probabilidade_depois <= 1 &&
        (i === 0 || p.perda >= r.excedencia[i - 1].perda));
  };
  document.querySelectorAll(".mc-ab-carregar").forEach(botao => botao.addEventListener("click", async () => {
    if (gravando) return;
    const atual = ++geracaoComparacao;
    guardarStatus.textContent = "Carregando comparação histórica…";
    try {
      const resposta = await SauronHTTP.json(botao.dataset.url);
      if (atual !== geracaoComparacao) return;
      const documento = resposta.documento, a = documento?.alternativas?.A, b = documento?.alternativas?.B;
      if (documento?.formato !== "sauron.comparacao-montecarlo/1" || !alternativaHistoricaValida(a) ||
          !alternativaHistoricaValida(b) || !alternativasCompativeis(a, b)) throw new Error("Registro incompatível ou incompleto.");
      alternativas.A = a; alternativas.B = b; historico = botao.dataset.id;
      guardarStatus.textContent = "Gráfico histórico carregado. Para guardar outra comparação, recalcule e capture A e B novamente.";
      mostrarAlternativas();
    } catch (erro) {
      if (atual === geracaoComparacao) guardarStatus.textContent = `Não foi possível abrir a comparação: ${erro.message}`;
    }
  }));
  guardarComparacao?.addEventListener("click", async () => {
    if (gravando || gravacaoIncerta || historico !== null || !alternativas.A || !alternativas.B || porId("mc-ab-resultado").hidden) return;
    geracaoComparacao++;
    gravando = true;
    guardarComparacao.disabled = true;
    guardarStatus.textContent = "Recalculando e guardando as alternativas no servidor…";
    try {
      const a = alternativas.A, b = alternativas.B;
      const resposta = await SauronHTTP.json(guardarComparacao.dataset.url, {method:"POST",
        headers:{"Content-Type":"application/json", "X-CSRFToken":laboratorio.querySelector("[name=csrfmiddlewaretoken]").value},
        body:JSON.stringify({A:a.parametros, B:b.parametros, assinatura_base:a.assinatura_base, versao_dados:a.versao_dados})});
      guardarStatus.textContent = `Comparação #${resposta.id} guardada. Recarregue a página para baixá-la no histórico.`;
    } catch (erro) {
      gravacaoIncerta = true;
      guardarStatus.textContent = `Não foi possível confirmar a gravação: ${erro.message} Ela pode ter sido concluída; verifique o histórico antes de refazer.`;
    } finally {
      gravando = false;
      mostrarAlternativas();
    }
  });
  for (const nome of ["A", "B"]) {
    porId(`mc-ab-capturar-${nome.toLowerCase()}`).addEventListener("click", () => {
      if (!resultadoAtual || gravando) return;
      geracaoComparacao++;
      if (historico !== null || gravacaoIncerta) { alternativas.A = alternativas.B = null; historico = null; gravacaoIncerta = false; }
      alternativas[nome] = JSON.parse(JSON.stringify(resultadoAtual));
      guardarStatus.textContent = "";
      mostrarAlternativas();
    });
  }
  porId("mc-ab-limpar").addEventListener("click", () => {
    if (gravando) return;
    geracaoComparacao++;
    historico = null;
    gravacaoIncerta = false;
    alternativas.A = alternativas.B = null;
    guardarStatus.textContent = "";
    mostrarAlternativas();
  });
  const limpar = () => {
    porId("mc-3d-conteudo").hidden = true;
    porId("mc-3d-status").textContent = "Aguardando resultado atualizado; a visualização anterior não representa os parâmetros atuais.";
    for (const id of ["mc-distribuicao", "mc-excedencia", "mc-comparacao", "mc-contribuicoes", "mc-excedencia-tabela", "mc-fontes", "mc-histograma-tabela", "mc-ranking"]) porId(id).replaceChildren();
    for (const id of ["mc-ganho", "mc-hipotese", "mc-escopo", "mc-qualidade"]) porId(id).textContent = "";
    for (const id of ["mc-kpi-media", "mc-kpi-p95", "mc-kpi-perda", "mc-kpi-reducao", "mc-percentil50", "mc-percentil90", "mc-percentil95"]) porId(id).textContent = "—";
    saida.textContent = "";
  };
  const mostrarQualidade = qualidade => {
    const alvo = porId("mc-qualidade");
    if (!qualidade || !Array.isArray(qualidade.componentes)) {
      alvo.textContent = "Qualidade das evidências: indisponível.";
      return;
    }
    const itens = qualidade.componentes.map(c => `${c.nome}: ${c.percentual == null ? "indeterminado" : `${c.percentual}%`} (${c.origem}${c.data ? `; data ${c.data}` : ""}${c.idade_dias != null ? `; idade ${c.idade_dias} dia(s)` : ""}${c.motivo ? `; ${c.motivo}` : ""})`);
    alvo.textContent = `Qualidade das evidências: ${qualidade.score == null ? "índice indisponível" : `${qualidade.score}%`}. ${itens.join(" · ")}. ${qualidade.aviso}`;
  };
  const desenhar = r => {
    if (r.horizonte_dias !== 30) throw new Error("Resultado incompatível com o horizonte de 30 dias. Atualize a página.");
    mostrarQualidade(r.qualidade_dados);
    if (!r.disponivel) {
      porId("mc-3d-conteudo").hidden = true;
      porId("mc-3d-status").textContent = "Visualização indisponível: dados insuficientes.";
      for (const id of ["mc-kpi-media", "mc-kpi-p95", "mc-kpi-perda", "mc-kpi-reducao", "mc-percentil50", "mc-percentil90", "mc-percentil95"]) porId(id).textContent = "—";
      for (const id of ["mc-distribuicao", "mc-excedencia", "mc-comparacao", "mc-contribuicoes", "mc-excedencia-tabela", "mc-fontes", "mc-histograma-tabela", "mc-ranking"]) porId(id).replaceChildren();
      porId("mc-ganho").textContent = "";
      porId("mc-frase").textContent = "Dados insuficientes para calcular perdas em 30 dias.";
      status.textContent = `${r.aviso} ${r.pendencias_total} vínculo(s) pendente(s).`;
      saida.textContent = r.pendencias.map(p => `${p.ativo} · ${p.cve}: ${p.motivo}`).join("\n");
      if (r.pendencias_limitadas) saida.textContent += "\nAté 100 pendências exibidas; o total considera todas.";
      status.dataset.erro = "1";
      return;
    }
    if (r.quantidade_incidencias === 0) {
      limpar();
      mostrarQualidade(r.qualidade_dados);
      porId("mc-frase").textContent = "Não há incidências elegíveis para esta análise.";
      status.textContent = "Cadastre e revise os vínculos do inventário. Ausência de registros não demonstra ausência de risco.";
      status.dataset.erro = "1";
      return;
    }
    // O componente gráfico cancela o evento somente após validar e desenhar o resultado.
    const superficie = new CustomEvent("sauron:superficie", {detail:r.superficie_visual, cancelable:true});
    document.dispatchEvent(superficie);
    porId("mc-3d-conteudo").hidden = !superficie.defaultPrevented;
    porId("mc-3d-status").textContent = superficie.defaultPrevented
      ? "Superfície atualizada com as amostras após as correções selecionadas."
      : "Visualização 3D indisponível ou incompatível com este resultado. Recarregue a página e tente novamente.";
    const a = r.antes, d = r.depois;
    porId("mc-kpi-media").textContent = moeda(a.media);
    porId("mc-kpi-p95").textContent = moeda(a.P95);
    porId("mc-kpi-perda").textContent = percentual(a.probabilidade_perda);
    porId("mc-kpi-reducao").textContent = moeda(r.ganho_media);
    for (const p of [50,90,95]) porId(`mc-percentil${p}`).textContent = moeda(a[`P${p}`]);
    const faixas = Array.isArray(r.histograma) ? r.histograma : [];
    const maior = faixas.length ? faixas[faixas.length-1].maximo : 0;
    const {svg, y} = quadro("Histograma de perdas em 30 dias. Os valores por faixa estão na tabela de distribuição.",
      Math.max(1, ...faixas.flatMap(f => [f.atual, f.depois])), numero,
      Array.from({length:5}, (_, i) => moedaEixo(maior*i/4)));
    faixas.forEach((f, i) => {
      const largura = 780 / faixas.length;
      for (const [valor, deslocamento, cor] of [[f.atual, 0, "#e6a46f"], [f.depois, largura*.46, "#8bd7be"]]) {
        const barra = svgNo("rect", {x:140+i*largura+deslocamento, y:y(valor), width:Math.max(1, largura*.44), height:Math.max(0,y(0)-y(valor)), fill:cor});
        barra.append(svgNo("title", {}, `${moeda(f.minimo)} a ${moeda(f.maximo)}: ${numero(valor)} cenários`));
        svg.append(barra);
      }
    });
    if (faixas.length && maior > 0) {
      [["P50", a.P50, 23], ["P95", a.P95, 46]].forEach(([rotulo, valor, altura]) => {
        const pos = Math.max(140, Math.min(920, 140 + valor / maior * 780));
        svg.append(svgNo("line", {x1:pos, y1:52, x2:pos, y2:292, class:"mc-percentil-linha"}));
        const texto = svgNo("text", {x:pos, y:altura, "text-anchor":"middle", class:"mc-percentil-rotulo"}, rotulo);
        texto.append(svgNo("title", {}, `${rotulo}: ${moeda(valor)}`));
        svg.append(texto);
      });
    }
    porId("mc-distribuicao").replaceChildren(svg);
    tabela("mc-histograma-tabela", faixas.map(f => [`${moeda(f.minimo)} a ${moeda(f.maximo)}`, numero(f.atual), numero(f.depois)]));
    const maxPerda = Math.max(1, ...r.excedencia.map(p => p.perda));
    const q = quadro("Frequência simulada em 30 dias de ultrapassar cada perda: cenário atual e após correções. Valores na tabela de excedência.", 1, percentual, Array.from({length:5},(_,i) => moedaEixo(maxPerda*i/4)));
    const xPerda = valor => 140 + valor/maxPerda*780;
    for (const [campo, classe] of [["probabilidade", "mc-linha"], ["probabilidade_depois", "mc-linha-depois"]]) {
      const d = r.excedencia.map((p,i) => `${i ? "L" : "M"}${xPerda(p.perda)},${q.y(p[campo])}`).join(" ");
      q.svg.append(svgNo("path", {d, class:classe}));
    }
    porId("mc-excedencia").replaceChildren(q.svg);
    porId("mc-frase").textContent = `Nos cenários hipotéticos de 30 dias, a média é ${moeda(a.media)}, a mediana é ${moeda(a.P50)} e o P95 é ${moeda(a.P95)}. Uma mediana zero pode coexistir com perdas elevadas em outros cenários.`;
    tabela("mc-comparacao", [["Mediana em 30 dias", moeda(a.P50), moeda(d.P50)], ["Perda média em 30 dias", moeda(a.media), moeda(d.media)],
      ["P90 dos cenários de 30 dias", moeda(a.P90), moeda(d.P90)], ["P5", moeda(a.P5), moeda(d.P5)],
      ["P95", moeda(a.P95), moeda(d.P95)], ["P99", moeda(a.P99), moeda(d.P99)], ["Cenários com alguma perda", percentual(a.probabilidade_perda), percentual(d.probabilidade_perda)]]);
    porId("mc-ganho").textContent = `Redução estimada da perda média em 30 dias: ${moeda(r.ganho_media)}.`;
    tabela("mc-contribuicoes", r.contribuicoes.map(c => [c.cve, moeda(c.media_atribuida), moeda(c.ganho_correcao)]));
    const ranking = [...r.contribuicoes].sort((x, y) => y.ganho_correcao - x.ganho_correcao).slice(0, 8);
    const maiorGanho = Math.max(0, ...ranking.map(c => c.ganho_correcao));
    const bloco = document.createDocumentFragment();
    ranking.forEach((item, i) => {
      const botao = document.createElement("button");
      botao.type = "button";
      botao.className = "mc-ranking-item";
      botao.setAttribute("aria-pressed", String([...selecao.querySelectorAll("input:checked")].some(c => c.value === item.cve)));
      botao.setAttribute("aria-label", `Comparar correção de ${item.cve}: redução marginal ${moeda(item.ganho_correcao)}`);
      const topo = document.createElement("span"); topo.className = "mc-ranking-topo";
      const titulo = document.createElement("strong"); titulo.textContent = `${String(i+1).padStart(2,"0")}  ${item.cve}`;
      const valor = document.createElement("span"); valor.textContent = moeda(item.ganho_correcao);
      topo.append(titulo, valor);
      const fundo = document.createElement("span"); fundo.className = "mc-ranking-fundo";
      const faixa = document.createElement("span"); faixa.className = "mc-ranking-barra";
      faixa.setAttribute("style", `width:${maiorGanho > 0 ? Math.max(0, Math.min(100, item.ganho_correcao / maiorGanho * 100)) : 0}%`);
      fundo.append(faixa); botao.append(topo, fundo);
      botao.addEventListener("click", () => {
        const entrada = [...selecao.querySelectorAll("input")].find(c => c.value === item.cve);
        if (entrada) { entrada.checked = !entrada.checked; filtrarCorrecoes(); agendar(true); }
      });
      bloco.append(botao);
    });
    porId("mc-ranking").replaceChildren(bloco);
    tabela("mc-excedencia-tabela", r.excedencia.map(p => [moeda(p.perda), percentual(p.probabilidade), percentual(p.probabilidade_depois)]));
    tabela("mc-fontes", r.entradas.map(e => [e.ativo, e.cve, e.epss == null ? "Não utilizado" : percentual(e.epss), e.origem_epss, e.epss_data || "—", percentual(e.probabilidade_cenario_30d), e.impacto_estimado ? "estimado por CVSS" : "vetor CVSS 3.x"]));
    porId("mc-hipotese").textContent = r.hipotese_epss;
    porId("mc-escopo").textContent = r.escopo;
    saida.textContent = `SIMULAÇÃO SEM GRAVAÇÃO\nPerda média: ${moeda(a.media)} → ${moeda(d.media)}\nRedução: ${moeda(r.ganho_media)}`;
    status.textContent = `${r.modo_demonstracao ? "DEMONSTRAÇÃO · Probabilidade fictícia; EPSS não utilizado. · " : ""}${numero(r.n)} cenários hipotéticos de 30 dias · seed ${r.seed} · ${numero(r.quantidade_ativos)} ativos · ${numero(r.quantidade_incidencias)} vínculos. Custos e fatores são hipóteses, sem garantia de ocorrência ou perda. Valores arredondados ao real.`;
    status.dataset.erro = "0";
  };
  const ler = () => {
    if (!parametros.reportValidity()) throw new Error("Confira os parâmetros destacados.");
    const campos = new FormData(parametros), valor = nome => Number(campos.get(nome));
    const custos = Object.fromEntries(["C","I","A"].map(dim => [dim, ["min","moda","max"].map(s => valor(`${dim}_${s}`))]));
    if (Object.values(custos).some(([a,m,b]) => !(a < m && m < b))) throw new Error("Cada faixa de custo exige mínimo < mais provável < máximo.");
    return {custos, n:valor("n"), seed:valor("seed"), teto:campos.get("teto") === "" ? null : valor("teto"),
      exposicao_internet:valor("exposicao_internet"), exposicao_interna:valor("exposicao_interna"),
      cves_corrigidas:[...selecao.querySelectorAll("input:checked")].map(c => c.value),
      incidencias_corrigidas:[...new Set([...selecaoIncidencias.querySelectorAll("input:checked")].map(c => c.value)
        .concat(laboratorio.elements.incidencias.value.split(",").map(v => v.trim()).filter(Boolean)))],
      modo_demonstracao: Boolean(modoDemo?.checked)};
  };
  const executar = async atual => {
    try {
      const dados = ler();
      controlador = new AbortController();
      painel.setAttribute("aria-busy", "true");
      status.textContent = "Recalculando os cenários…";
      const r = await SauronHTTP.json(laboratorio.action, {method:"POST", signal:controlador.signal,
        headers:{"Content-Type":"application/json", "X-CSRFToken":laboratorio.querySelector("[name=csrfmiddlewaretoken]").value}, body:JSON.stringify(dados)});
      if (atual === geracao) {
        desenhar(r);
        if (r.disponivel && r.quantidade_incidencias > 0 && /^[0-9a-f]{64}$/.test(r.assinatura_base || "") &&
            /^[0-9a-f]{64}$/.test(r.versao_dados || "") && typeof r.versao_modelo === "string" &&
            r.parametros && Array.isArray(r.parametros.cves_corrigidas) && Array.isArray(r.parametros.incidencias_corrigidas)) {
          // A superfície 3D pode conter milhares de amostras; a comparação só
          // precisa dos resumos e dos pontos comuns da curva de excedência.
          resultadoAtual = {
            assinatura_base:r.assinatura_base, versao_dados:r.versao_dados, versao_modelo:r.versao_modelo,
            horizonte_dias:r.horizonte_dias, n:r.n, seed:r.seed, antes:r.antes, depois:r.depois,
            parametros:r.parametros,
            excedencia:r.excedencia.map(p => ({perda:p.perda, probabilidade_depois:p.probabilidade_depois}))
          };
          porId("mc-ab-capturar-a").disabled = porId("mc-ab-capturar-b").disabled = false;
        }
      }
    } catch (erro) {
      if (atual !== geracao || erro.name === "AbortError") return;
      status.textContent = `Não foi possível atualizar: ${erro.message} Confira os parâmetros e tente novamente; não há resultado atualizado.`;
      if (erro.reautenticacao) {
        const link = document.createElement("a");
        link.href = "/mfa/";
        link.textContent = " Confirmar MFA";
        status.append(link);
      }
      status.dataset.erro = "1";
    } finally {
      if (atual === geracao) painel.setAttribute("aria-busy", "false");
    }
  };
  const agendar = (imediato=false) => {
    clearTimeout(temporizador);
    controlador?.abort();
    resultadoAtual = null;
    porId("mc-ab-capturar-a").disabled = porId("mc-ab-capturar-b").disabled = true;
    const atual = ++geracao;
    limpar();
    porId("mc-frase").textContent = "Aguardando cálculo dos cenários de 30 dias.";
    status.textContent = "Parâmetros alterados; aguardando recálculo…";
    temporizador = setTimeout(() => executar(atual), imediato ? 0 : 450);
  };
  parametros.addEventListener("input", () => agendar());
  parametros.addEventListener("submit", e => {e.preventDefault(); agendar(true);});
  laboratorio.addEventListener("submit", e => {e.preventDefault(); agendar(true);});
  laboratorio.elements.incidencias.addEventListener("input", () => agendar());
  selecao.addEventListener("change", () => { filtrarCorrecoes(); agendar(); });
  selecaoIncidencias.addEventListener("change", () => { filtrarCorrecoes(); agendar(); });
  modoDemo?.addEventListener("change", () => agendar(true));
  laboratorio.querySelector("#reset-simulation").addEventListener("click", () => {
    laboratorio.elements.incidencias.value = "";
    selecao.querySelectorAll("input").forEach(c => {c.checked=false;});
    selecaoIncidencias.querySelectorAll("input").forEach(c => {c.checked=false;});
    filtrarCorrecoes();
    agendar(true);
  });
  filtrarCorrecoes();
  agendar(true);
});
