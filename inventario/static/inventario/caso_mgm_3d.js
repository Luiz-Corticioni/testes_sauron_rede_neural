/* Projeção interativa dos resultados calculados no servidor; sem bibliotecas externas. */
(() => {
  'use strict';
  const tela = document.getElementById('caso-3d');
  const controle = document.getElementById('caso-3d-rotacao');
  const bloco = document.getElementById('caso-3d-dados');
  const dias = document.getElementById('caso-3d-dias');
  const reducao = document.getElementById('caso-3d-reducao');
  const metrica = document.getElementById('caso-3d-metrica');
  const leitura = document.getElementById('caso-3d-leitura');
  const volta = document.getElementById('caso-3d-restaurar');
  const diasValor = document.getElementById('caso-3d-dias-valor');
  const reducaoValor = document.getElementById('caso-3d-reducao-valor');
  if (!tela || !controle || !bloco || !dias || !reducao || !metrica || !leitura || !volta || !diasValor || !reducaoValor || !tela.getContext) return;
  const contexto = tela.getContext('2d');
  if (!contexto) return;
  let dados;
  try { dados = JSON.parse(bloco.textContent); } catch (_) { return; }
  if (!dados.valores || !dados.p95 || !dados.dias || !dados.reducoes || !dados.selecionado) return;
  let maximo = 1;
  const formato = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 });
  let angulo = Number(controle.value);
  function valorExplorado(referencia) {
    return referencia * (dados.fixo + (1 - dados.fixo) * Number(dias.value) / 10) * (1 - Number(reducao.value) / 100);
  }
  function projeta(dias, reducao, perda) {
    const a = angulo * Math.PI / 180;
    const x = dias / 30 - .5, y = reducao / 100 - .5;
    const horizontal = x * Math.cos(a) - y * Math.sin(a);
    const profundidade = x * Math.sin(a) + y * Math.cos(a);
    return { x: 450 + 470 * horizontal, y: 350 + 175 * profundidade - 195 * perda / maximo, profundidade };
  }
  function linha(a, b, cor, largura = 1) {
    contexto.beginPath(); contexto.moveTo(a.x, a.y); contexto.lineTo(b.x, b.y);
    contexto.strokeStyle = cor; contexto.lineWidth = largura; contexto.stroke();
  }
  function desenhar() {
    const c = contexto;
    const valores = metrica.value === 'p95' ? dados.p95 : dados.valores;
    const perda = valorExplorado(metrica.value === 'p95' ? dados.p95_referencia : dados.media_referencia);
    maximo = Math.max(1, ...valores.flat(), perda);
    diasValor.textContent = `${formato.format(Number(dias.value))} dias`;
    reducaoValor.textContent = `${formato.format(Number(reducao.value))}%`;
    leitura.textContent = `Ponto explorado: média US$ ${formato.format(valorExplorado(dados.media_referencia))} mi; P95 US$ ${formato.format(valorExplorado(dados.p95_referencia))} mi. Sem incluir o custo do controle.`;
    c.clearRect(0, 0, tela.width, tela.height);
    const fundo = c.createLinearGradient(0, 0, 900, 540);
    fundo.addColorStop(0, '#1b1a23'); fundo.addColorStop(1, '#100f15');
    c.fillStyle = fundo; c.fillRect(0, 0, 900, 540);
    for (let i = 0; i <= 10; i++) {
      linha(projeta(i * 3, 0, 0), projeta(i * 3, 100, 0), '#8d7a7955');
      linha(projeta(0, i * 10, 0), projeta(30, i * 10, 0), '#8d7a7955');
    }
    const celulas = [];
    for (let j = 0; j < dados.reducoes.length - 1; j++) {
      for (let i = 0; i < dados.dias.length - 1; i++) {
        const pontos = [projeta(dados.dias[i], dados.reducoes[j], valores[j][i]),
          projeta(dados.dias[i + 1], dados.reducoes[j], valores[j][i + 1]),
          projeta(dados.dias[i + 1], dados.reducoes[j + 1], valores[j + 1][i + 1]),
          projeta(dados.dias[i], dados.reducoes[j + 1], valores[j + 1][i])];
        celulas.push({ pontos, profundidade: pontos.reduce((s, p) => s + p.profundidade, 0) / 4,
          intensidade: (valores[j][i] + valores[j + 1][i + 1]) / (2 * maximo) });
      }
    }
    celulas.sort((a, b) => a.profundidade - b.profundidade);
    for (const celula of celulas) {
      const t = celula.intensidade;
      c.beginPath(); celula.pontos.forEach((p, i) => i ? c.lineTo(p.x, p.y) : c.moveTo(p.x, p.y)); c.closePath();
      c.fillStyle = `rgb(${Math.round(51 + 184 * t)},${Math.round(132 - 43 * t)},${Math.round(143 - 74 * t)})`;
      c.fill(); c.strokeStyle = '#dec7b44a'; c.lineWidth = .8; c.stroke();
    }
    const origem = projeta(0, 0, 0), dx = projeta(30, 0, 0), ry = projeta(0, 100, 0), altura = projeta(0, 0, maximo);
    linha(origem, dx, '#e6c8ae', 2); linha(origem, ry, '#a9d9cc', 2); linha(origem, altura, '#d7d0d2', 2);
    function rotulo(texto, x, y) {
      c.fillText(texto, Math.max(12, Math.min(888 - c.measureText(texto).width, x)), Math.max(42, Math.min(525, y)));
    }
    c.font = 'bold 18px system-ui, sans-serif'; c.fillStyle = '#f4e5d9';
    rotulo('DURAÇÃO · 30 dias', dx.x - 25, dx.y + 26);
    rotulo('REDUÇÃO · 100%', ry.x - 80, ry.y + 28);
    rotulo(metrica.value === 'p95' ? 'PERDA · P95' : 'PERDA MÉDIA', altura.x - 42, altura.y - 18);
    c.font = '17px system-ui, sans-serif'; c.fillStyle = '#d8c8bf';
    rotulo(`US$ ${formato.format(maximo)} mi`, altura.x - 42, altura.y + 1);
    const ponto = projeta(Number(dias.value), Number(reducao.value), perda);
    const base = projeta(Number(dias.value), Number(reducao.value), 0);
    linha(base, ponto, '#fff4dfaa', 1.5);
    c.beginPath(); c.arc(ponto.x, ponto.y, 10, 0, 2 * Math.PI); c.fillStyle = '#fff2d966'; c.fill();
    c.beginPath(); c.arc(ponto.x, ponto.y, 5, 0, 2 * Math.PI); c.fillStyle = '#fff5df'; c.fill();
    c.font = 'bold 18px system-ui, sans-serif'; c.fillStyle = '#fff5df';
    const valorPonto = `PONTO · US$ ${formato.format(perda)} mi`;
    const larguraPonto = c.measureText(valorPonto).width + 24;
    c.fillStyle = '#16141dea'; c.fillRect(888 - larguraPonto, 43, larguraPonto, 30);
    c.fillStyle = '#fff5df'; c.fillText(valorPonto, 900 - larguraPonto, 64);
  }
  controle.addEventListener('input', () => { angulo = Number(controle.value); desenhar(); });
  [dias, reducao, metrica].forEach(elemento => elemento.addEventListener('input', desenhar));
  volta.addEventListener('click', () => {
    dias.value = dados.selecionado.dias; reducao.value = dados.selecionado.reducao;
    metrica.value = 'media'; angulo = -25; controle.value = angulo; desenhar();
  });
  let arrasto = null;
  tela.addEventListener('pointerdown', evento => {
    arrasto = { x: evento.clientX, angulo }; tela.setPointerCapture(evento.pointerId);
  });
  tela.addEventListener('pointermove', evento => {
    if (!arrasto) return;
    angulo = Math.max(-75, Math.min(75, arrasto.angulo + (evento.clientX - arrasto.x) * .35));
    controle.value = angulo; desenhar();
  });
  ['pointerup', 'pointercancel', 'lostpointercapture'].forEach(nome => tela.addEventListener(nome, () => { arrasto = null; }));
  desenhar();
})();
