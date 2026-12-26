/* A cena projeta os resumos e as amostras existentes, sem novos sorteios. */
(() => {
  'use strict';
  const id = nome => document.getElementById(`caso-3d-${nome}`);
  const tela = document.getElementById('caso-3d');
  const bloco = id('dados'), controle = id('rotacao'), dias = id('dias'), reducao = id('reducao');
  const metrica = id('metrica'), leitura = id('leitura'), volta = id('restaurar');
  const diasValor = id('dias-valor'), reducaoValor = id('reducao-valor');
  const painelDistribuicao = id('distribuicao'), resumoDistribuicao = id('distribuicao-resumo'), tabelaDistribuicao = id('distribuicao-tabela');
  const legendaContornos = id('contornos');
  const statusRenderizador = id('renderizador');
  const matematica = window.SauronMGM3D;
  if (!tela || !controle || !dias || !reducao || !metrica || !leitura || !volta || !diasValor || !reducaoValor || !matematica) return;
  const c = tela.getContext('2d');
  if (!c) return;
  let iniciais;
  try { iniciais = bloco ? JSON.parse(bloco.textContent) : null; } catch (_) { iniciais = null; }
  let dados = null;

  const formatos = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 });
  const moeda = valor => formatos.format(valor);
  const cameras = {
    isometrica: { angulo: -25, profundidade: 175, altura: 195, centro: 350 },
    topo: { angulo: 0, profundidade: 300, altura: 30, centro: 300 },
    perfil: { angulo: -25, profundidade: 75, altura: 230, centro: 390 },
  };
  const botoesCamera = [...document.querySelectorAll('[data-camera]')];
  let camera = cameras.isometrica, angulo = Number(controle.value);
  let celulasAtuais = [];
  let maximo = 1;
  const fator = (d, r) => matematica.fator(dados.fixo, d, r, dados.dias_base || 10);
  const perda = (referencia, d, r) => referencia * fator(d, r);
  const excedencia = (d, r) => matematica.excedencia(dados.amostras_ordenadas, fator(d, r), dados.limiar);
  const central = () => metrica.value === 'p95' ? dados.p95_referencia : dados.media_referencia;
  let renderizadorGL = null;
  try {
    if (window.SauronMGMGL) renderizadorGL = window.SauronMGMGL.criarRenderer(document, () => {
      renderizadorGL = null; desenhar();
    });
  } catch (_) { renderizadorGL = null; }

  function projeta(d, r, valor) {
    const a = angulo * Math.PI / 180, x = d / 30 - .5, y = r / 100 - .5;
    const horizontal = x * Math.cos(a) - y * Math.sin(a);
    const profundidade = x * Math.sin(a) + y * Math.cos(a);
    return { x: 450 + 470 * horizontal, y: camera.centro + camera.profundidade * profundidade - camera.altura * valor / maximo, profundidade };
  }
  function linha(a, b, cor, largura = 1, tracejada = false) {
    c.beginPath(); c.moveTo(a.x, a.y); c.lineTo(b.x, b.y);
    c.strokeStyle = cor; c.lineWidth = largura; c.setLineDash(tracejada ? [5, 5] : []); c.stroke(); c.setLineDash([]);
  }
  function rotulo(texto, x, y) {
    c.fillText(texto, Math.max(12, Math.min(888 - c.measureText(texto).width, x)), Math.max(42, Math.min(525, y)));
  }
  function poligono(pontos, preenchimento, borda) {
    c.beginPath(); pontos.forEach((p, i) => i ? c.lineTo(p.x, p.y) : c.moveTo(p.x, p.y)); c.closePath();
    c.fillStyle = preenchimento; c.fill();
    if (borda) { c.strokeStyle = borda; c.lineWidth = .7; c.stroke(); }
  }
  function desenharPiso() {
    for (let i = 0; i <= 5; i++) {
      linha(projeta(i * 6, 0, 0), projeta(i * 6, 100, 0), '#c1b0a329');
      linha(projeta(0, i * 20, 0), projeta(30, i * 20, 0), '#c1b0a329');
    }
    // Para uma altura fixa, a redução é resolvida a partir do mesmo modelo multiplicativo.
    [0.25, 0.5, 0.75].forEach(fracao => {
      const nivel = maximo * fracao;
      let anterior = null;
      for (let d = 0; d <= 30; d += .5) {
        const semControle = perda(central(), d, 0);
        const r = semControle > 0 ? 100 * (1 - nivel / semControle) : -1;
        if (r < 0 || r > 100) { anterior = null; continue; }
        const ponto = projeta(d, r, 0);
        if (anterior) linha(anterior, ponto, '#f5e5bd99', 1.6, true);
        anterior = ponto;
      }
    });
  }
  function desenharFaixa() {
    const lados = [
      dados.dias.map(d => [d, 0]), dados.dias.map(d => [d, 100]),
      dados.reducoes.map(r => [0, r]), dados.reducoes.map(r => [30, r]),
    ];
    for (const lado of lados) {
      for (let i = 0; i < lado.length - 1; i++) {
        const [d1, r1] = lado[i], [d2, r2] = lado[i + 1];
        poligono([projeta(d1, r1, perda(dados.p5_referencia, d1, r1)),
          projeta(d2, r2, perda(dados.p5_referencia, d2, r2)),
          projeta(d2, r2, perda(dados.p95_referencia, d2, r2)),
          projeta(d1, r1, perda(dados.p95_referencia, d1, r1))], '#83cbd722');
      }
    }
    for (const lado of lados) {
      for (let i = 0; i < lado.length - 1; i++) {
        const [d1, r1] = lado[i], [d2, r2] = lado[i + 1];
        linha(projeta(d1, r1, perda(dados.p95_referencia, d1, r1)), projeta(d2, r2, perda(dados.p95_referencia, d2, r2)), '#eaf4ebbb', 1.8);
        linha(projeta(d1, r1, perda(dados.p5_referencia, d1, r1)), projeta(d2, r2, perda(dados.p5_referencia, d2, r2)), '#d8d7f5aa', 1.4, true);
      }
    }
  }
  function desenharSuperficie() {
    const celulas = [];
    for (let j = 0; j < dados.reducoes.length - 1; j++) {
      for (let i = 0; i < dados.dias.length - 1; i++) {
        const d1 = dados.dias[i], d2 = dados.dias[i + 1], r1 = dados.reducoes[j], r2 = dados.reducoes[j + 1];
        const pontos = [[d1, r1], [d2, r1], [d2, r2], [d1, r2]].map(([d, r]) => ({
          ...projeta(d, r, perda(central(), d, r)), dias: d, reducao: r,
        }));
        const rgb = matematica.cor(excedencia((d1 + d2) / 2, (r1 + r2) / 2));
        celulas.push({ pontos, rgb, cor: `rgb(${rgb.join(',')})`, profundidade: pontos.reduce((s, p) => s + p.profundidade, 0) / 4 });
      }
    }
    celulas.sort((a, b) => a.profundidade - b.profundidade);
    celulasAtuais = celulas;
    if (renderizadorGL) {
      try {
        if (renderizadorGL.renderizar(celulas, central(), maximo, dados.fixo, dados.dias_base || 10)) {
          c.drawImage(renderizadorGL.canvas, 0, 0);
          if (statusRenderizador) statusRenderizador.textContent = 'Superfície com aceleração WebGL; faixa e rótulos em canvas.';
          return;
        }
      } catch (_) { /* A mesma malha é desenhada pelo fallback abaixo. */ }
      renderizadorGL = null;
    }
    if (statusRenderizador) statusRenderizador.textContent = 'Superfície em canvas; aceleração WebGL indisponível.';
    for (const celula of celulas) poligono(celula.pontos, celula.cor, '#ffffff0c');
  }
  function desenharEixos() {
    const origem = projeta(0, 0, 0), dx = projeta(30, 0, 0), ry = projeta(0, 100, 0), altura = projeta(0, 0, maximo);
    linha(origem, dx, '#ead6bf', 2); linha(origem, ry, '#bce4d9', 2); linha(origem, altura, '#ece4e3', 2);
    c.font = 'bold 17px system-ui, sans-serif'; c.fillStyle = '#f4e5d9';
    rotulo('DURAÇÃO · 30 dias', dx.x - 25, dx.y + 26);
    rotulo('REDUÇÃO · 100%', ry.x - 80, ry.y + 28);
    rotulo(metrica.value === 'p95' ? 'PERDA · P95' : 'PERDA MÉDIA', altura.x - 42, altura.y - 18);
    c.font = '16px system-ui, sans-serif'; c.fillStyle = '#d8c8bf';
    rotulo(`${dados.moeda || 'US$'} ${moeda(maximo)} mi`, altura.x - 42, altura.y + 1);
  }
  function desenharMarcador(d, r) {
    const ponto = projeta(d, r, perda(central(), d, r)), base = projeta(d, r, 0);
    linha(base, ponto, '#fff4dfe0', 1.7, true);
    c.beginPath(); c.arc(ponto.x, ponto.y, 10, 0, 2 * Math.PI); c.fillStyle = '#fff2d966'; c.fill();
    c.beginPath(); c.arc(ponto.x, ponto.y, 5, 0, 2 * Math.PI); c.fillStyle = '#fff5df'; c.fill();
    const textos = [`MÉDIA · ${dados.moeda || 'US$'} ${moeda(perda(dados.media_referencia, d, r))} mi`, `P95 · ${dados.moeda || 'US$'} ${moeda(perda(dados.p95_referencia, d, r))} mi`];
    c.font = 'bold 16px system-ui, sans-serif';
    const largura = Math.max(...textos.map(texto => c.measureText(texto).width)) + 24;
    c.fillStyle = '#16141deF'; c.fillRect(888 - largura, 40, largura, 53);
    c.fillStyle = '#fff5df'; textos.forEach((texto, i) => c.fillText(texto, 900 - largura, 60 + i * 22));
  }
  function desenharDistribuicao() {
    if (!dados || !painelDistribuicao || !resumoDistribuicao || !tabelaDistribuicao) return;
    const grafico = painelDistribuicao.getContext('2d');
    if (!grafico) return;
    const r = Number(reducao.value), duracoes = [0, 5, 10, 20, 30], amostras = dados.amostras_ordenadas;
    const extremo = (amostras[amostras.length - 1] || 0) * fator(30, r);
    const historicos = duracoes.map(d => matematica.histograma(amostras, fator(d, r), extremo, 30));
    const frequenciaMaxima = Math.max(1, ...historicos.flat());
    grafico.clearRect(0, 0, 900, 310); grafico.fillStyle = '#15151c'; grafico.fillRect(0, 0, 900, 310);
    grafico.font = '15px system-ui, sans-serif'; grafico.lineWidth = 2;
    const cores = ['#bdc8f3', '#89b5db', '#82d3cf', '#b4d9a1', '#e4bf8f'];
    historicos.forEach((hist, linhaIndice) => {
      const base = 50 + linhaIndice * 48;
      grafico.strokeStyle = '#7e777844'; grafico.beginPath(); grafico.moveTo(100, base); grafico.lineTo(850, base); grafico.stroke();
      grafico.fillStyle = '#dfd2c9'; grafico.fillText(`${duracoes[linhaIndice]} dias`, 12, base);
      grafico.beginPath(); grafico.moveTo(100, base);
      hist.forEach((quantidade, i) => grafico.lineTo(100 + (i + .5) * 750 / hist.length, base - 32 * quantidade / frequenciaMaxima));
      grafico.lineTo(850, base); grafico.strokeStyle = cores[linhaIndice]; grafico.lineWidth = 2; grafico.stroke();
    });
    grafico.fillStyle = '#dfd2c9'; grafico.fillText(`${dados.moeda || 'US$'} 0 mi`, 100, 303);
    grafico.textAlign = 'right'; grafico.fillText(`${dados.moeda || 'US$'} ${moeda(extremo)} mi`, 850, 303); grafico.textAlign = 'left';
    resumoDistribuicao.textContent = `Redução explorada: ${moeda(r)}%. As alturas representam contagens por faixa, na mesma escala para todas as durações.`;
    tabelaDistribuicao.replaceChildren(...duracoes.map(d => {
      const escala = fator(d, r), item = document.createElement('li');
      item.textContent = `${d} dias: P5 ${dados.moeda || 'US$'} ${moeda(matematica.quantil(amostras, .05) * escala)} mi; mediana ${dados.moeda || 'US$'} ${moeda(matematica.quantil(amostras, .5) * escala)} mi; P95 ${dados.moeda || 'US$'} ${moeda(matematica.quantil(amostras, .95) * escala)} mi.`;
      return item;
    }));
  }
  function desenhar() {
    if (!dados) return;
    const d = Number(dias.value), r = Number(reducao.value);
    diasValor.textContent = `${moeda(d)} dias`; reducaoValor.textContent = `${moeda(r)}%`;
    leitura.textContent = `Ponto explorado: média ${dados.moeda || 'US$'} ${moeda(perda(dados.media_referencia, d, r))} mi; P5 ${dados.moeda || 'US$'} ${moeda(perda(dados.p5_referencia, d, r))} mi; P95 ${dados.moeda || 'US$'} ${moeda(perda(dados.p95_referencia, d, r))} mi; ${moeda(excedencia(d, r) * 100)}% acima de ${dados.moeda || 'US$'} ${moeda(dados.limiar)} mi. Sem incluir o custo do controle.`;
    if (legendaContornos) legendaContornos.textContent = `Contornos projetados no piso: ${dados.moeda || 'US$'} ${moeda(maximo * .25)}, ${moeda(maximo * .5)} e ${moeda(maximo * .75)} mi, quando atingidos pela superfície selecionada.`;
    c.clearRect(0, 0, tela.width, tela.height);
    const fundo = c.createLinearGradient(0, 0, 900, 540);
    fundo.addColorStop(0, '#1d1b25'); fundo.addColorStop(1, '#10131b'); c.fillStyle = fundo; c.fillRect(0, 0, 900, 540);
    desenharPiso(); desenharFaixa(); desenharSuperficie(); desenharFaixa(); desenharEixos(); desenharMarcador(d, r);
  }
  function selecionarCamera(nome) {
    camera = cameras[nome]; angulo = camera.angulo; controle.value = angulo;
    botoesCamera.forEach(botao => botao.setAttribute('aria-pressed', String(botao.dataset.camera === nome)));
    desenhar();
  }
  controle.addEventListener('input', () => { angulo = Number(controle.value); desenhar(); });
  [dias, reducao, metrica].forEach(elemento => elemento.addEventListener('input', desenhar));
  reducao.addEventListener('input', desenharDistribuicao);
  volta.addEventListener('click', () => {
    if (!dados) return;
    dias.value = dados.selecionado.dias; reducao.value = dados.selecionado.reducao; metrica.value = 'media'; selecionarCamera('isometrica'); desenharDistribuicao();
  });
  botoesCamera.forEach(botao => botao.addEventListener('click', () => selecionarCamera(botao.dataset.camera)));
  function selecionarNaTela(evento) {
    const retangulo = tela.getBoundingClientRect();
    if (!retangulo.width || !retangulo.height) return;
    const ponto = { x: (evento.clientX - retangulo.left) * tela.width / retangulo.width,
      y: (evento.clientY - retangulo.top) * tela.height / retangulo.height };
    const selecionado = matematica.selecionarPonto(ponto, celulasAtuais);
    if (!selecionado) return;
    dias.value = Math.max(0, Math.min(30, selecionado.dias));
    reducao.value = Math.max(0, Math.min(100, selecionado.reducao));
    desenhar(); desenharDistribuicao();
  }
  let arrasto = null;
  tela.addEventListener('pointerdown', evento => {
    if (evento.button !== 0 || !evento.isPrimary) return;
    arrasto = { id: evento.pointerId, x: evento.clientX, y: evento.clientY, angulo, moveu: false };
    tela.setPointerCapture(evento.pointerId);
  });
  tela.addEventListener('pointermove', evento => {
    if (!arrasto || arrasto.id !== evento.pointerId) return;
    if (Math.hypot(evento.clientX - arrasto.x, evento.clientY - arrasto.y) < 6 && !arrasto.moveu) return;
    arrasto.moveu = true;
    angulo = Math.max(-75, Math.min(75, arrasto.angulo + (evento.clientX - arrasto.x) * .35));
    controle.value = angulo; desenhar();
  });
  tela.addEventListener('pointerup', evento => {
    if (arrasto && arrasto.id === evento.pointerId && !arrasto.moveu) selecionarNaTela(evento);
    arrasto = null;
  });
  ['pointercancel', 'lostpointercapture'].forEach(nome => tela.addEventListener(nome, () => { arrasto = null; }));
  function superficieValida(s) {
    if (!s || !Array.isArray(s.dias) || s.dias.length < 2 || !Array.isArray(s.reducoes) || s.reducoes.length < 2 ||
        !Array.isArray(s.amostras_ordenadas) || !s.amostras_ordenadas.length || !s.selecionado) return false;
    const crescente = (valores, minimo, maximo) => valores.every((v, i) => Number.isFinite(v) && v >= minimo && v <= maximo && (i === 0 || v > valores[i - 1]));
    const numeros = [s.fixo, s.media_referencia, s.p5_referencia, s.p95_referencia, s.limiar, s.selecionado.dias, s.selecionado.reducao];
    if (!numeros.every(Number.isFinite) || s.fixo < 0 || s.fixo > 1 || s.media_referencia < 0 || s.p5_referencia < 0 ||
        s.p95_referencia < s.p5_referencia || s.limiar < 0 || s.selecionado.dias < 0 || s.selecionado.dias > 30 ||
        s.selecionado.reducao < 0 || s.selecionado.reducao > 100 || (s.dias_base !== undefined && (!Number.isFinite(s.dias_base) || s.dias_base <= 0)) ||
        !crescente(s.dias, 0, 30) || s.dias[0] !== 0 || s.dias[s.dias.length - 1] !== 30 ||
        !crescente(s.reducoes, 0, 100) || s.reducoes[0] !== 0 || s.reducoes[s.reducoes.length - 1] !== 100) return false;
    if (!s.amostras_ordenadas.every((v, i) => Number.isFinite(v) && v >= 0 && (i === 0 || v >= s.amostras_ordenadas[i - 1]))) return false;
    return [s.valores, s.p95].every(matriz => Array.isArray(matriz) && matriz.length === s.reducoes.length &&
      matriz.every(linha => Array.isArray(linha) && linha.length === s.dias.length && linha.every(v => Number.isFinite(v) && v >= 0)));
  }
  function atualizar(novos) {
    if (!superficieValida(novos)) return false;
    dados = novos;
    maximo = Math.max(1, ...dados.p95.flat(), ...dados.valores.flat());
    dias.value = dados.selecionado.dias;
    reducao.value = dados.selecionado.reducao;
    metrica.value = 'media';
    const legenda = document.getElementById('caso-3d-limiar');
    if (legenda) legenda.textContent = `Cor: cenários acima de ${dados.moeda || 'US$'} ${moeda(dados.limiar)} mi`;
    desenhar();
    desenharDistribuicao();
    return true;
  }
  document.addEventListener('sauron:superficie', evento => { if (atualizar(evento.detail)) evento.preventDefault(); });
  if (bloco && !atualizar(iniciais) && statusRenderizador) statusRenderizador.textContent = 'Visualização indisponível: dados da superfície incompatíveis.';
})();
