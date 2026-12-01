/* Cálculos visuais puros sobre as amostras já produzidas pelo servidor. */
((raiz) => {
  'use strict';
  function fator(fixo, dias, reducao, diasBase = 10) {
    return (fixo + (1 - fixo) * dias / diasBase) * (1 - reducao / 100);
  }
  function excedencia(ordenadas, escala, limiar) {
    if (!ordenadas.length) return 0;
    let inicio = 0, fim = ordenadas.length;
    while (inicio < fim) {
      const meio = Math.floor((inicio + fim) / 2);
      if (ordenadas[meio] * escala <= limiar) inicio = meio + 1;
      else fim = meio;
    }
    return (ordenadas.length - inicio) / ordenadas.length;
  }
  function cor(probabilidade) {
    const cores = [[68, 1, 84], [59, 82, 139], [33, 145, 140], [94, 201, 98], [253, 231, 37]];
    const posicao = Math.max(0, Math.min(1, probabilidade)) * (cores.length - 1);
    const indice = Math.min(cores.length - 2, Math.floor(posicao));
    const frac = posicao - indice;
    return cores[indice].map((canal, i) => Math.round(canal + frac * (cores[indice + 1][i] - canal)));
  }
  function histograma(ordenadas, escala, maximo, numeroFaixas) {
    const faixas = Array(numeroFaixas).fill(0);
    if (maximo <= 0) { faixas[0] = ordenadas.length; return faixas; }
    for (const valor of ordenadas) {
      const indice = Math.min(numeroFaixas - 1, Math.max(0, Math.floor(valor * escala / maximo * numeroFaixas)));
      faixas[indice]++;
    }
    return faixas;
  }
  function quantil(ordenadas, p) {
    if (!ordenadas.length) return 0;
    const posicao = (ordenadas.length - 1) * p, inferior = Math.floor(posicao);
    const fracao = posicao - inferior;
    return ordenadas[inferior] * (1 - fracao) + ordenadas[Math.min(inferior + 1, ordenadas.length - 1)] * fracao;
  }
  function pontoNoTriangulo(ponto, a, b, c) {
    const determinante = (b.y - c.y) * (a.x - c.x) + (c.x - b.x) * (a.y - c.y);
    if (Math.abs(determinante) < 1e-9) return null;
    const u = ((b.y - c.y) * (ponto.x - c.x) + (c.x - b.x) * (ponto.y - c.y)) / determinante;
    const v = ((c.y - a.y) * (ponto.x - c.x) + (a.x - c.x) * (ponto.y - c.y)) / determinante;
    const w = 1 - u - v;
    if (u < -1e-9 || v < -1e-9 || w < -1e-9) return null;
    return { dias: u * a.dias + v * b.dias + w * c.dias,
      reducao: u * a.reducao + v * b.reducao + w * c.reducao };
  }
  function selecionarPonto(ponto, celulas) {
    for (let i = celulas.length - 1; i >= 0; i--) {
      const [a, b, c, d] = celulas[i].pontos;
      const resultado = pontoNoTriangulo(ponto, a, b, c) || pontoNoTriangulo(ponto, a, c, d);
      if (resultado) return resultado;
    }
    return null;
  }
  const api = { fator, excedencia, cor, histograma, quantil, pontoNoTriangulo, selecionarPonto };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else raiz.SauronMGM3D = api;
})(typeof window === 'undefined' ? globalThis : window);
