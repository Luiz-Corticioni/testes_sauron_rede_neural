/* Cálculos visuais puros sobre as amostras já produzidas pelo servidor. */
((raiz) => {
  'use strict';
  function fator(fixo, dias, reducao) {
    return (fixo + (1 - fixo) * dias / 10) * (1 - reducao / 100);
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
  const api = { fator, excedencia, cor, histograma, quantil };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else raiz.SauronMGM3D = api;
})(typeof window === 'undefined' ? globalThis : window);
