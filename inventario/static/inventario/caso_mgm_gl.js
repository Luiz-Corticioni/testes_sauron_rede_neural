/* Superfície opcional acelerada; eixos e faixa continuam no canvas principal. */
((raiz) => {
  'use strict';
  const vertice = `attribute vec3 posicao; attribute vec3 cor; attribute float luz;
    varying vec3 corFinal; void main() { gl_Position = vec4(posicao, 1.0);
    corFinal = cor * (0.92 + 0.08 * luz); }`;
  const fragmento = `precision mediump float; varying vec3 corFinal;
    void main() { gl_FragColor = vec4(corFinal, 1.0); }`;

  function compilar(gl, tipo, codigo) {
    const shader = gl.createShader(tipo);
    if (!shader) return null;
    gl.shaderSource(shader, codigo); gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) { gl.deleteShader(shader); return null; }
    return shader;
  }
  function criarRenderer(documento, aoPerderContexto) {
    let canvas, gl;
    try {
      canvas = documento.createElement('canvas'); canvas.width = 900; canvas.height = 540;
      gl = canvas.getContext('webgl', {alpha: true, depth: true, preserveDrawingBuffer: true});
    } catch (_) { return null; }
    if (!gl) return null;
    let perdido = false;
    const vs = compilar(gl, gl.VERTEX_SHADER, vertice), fs = compilar(gl, gl.FRAGMENT_SHADER, fragmento);
    if (!vs || !fs) { if (vs) gl.deleteShader(vs); if (fs) gl.deleteShader(fs); return null; }
    const programa = gl.createProgram();
    if (!programa) { gl.deleteShader(vs); gl.deleteShader(fs); return null; }
    gl.attachShader(programa, vs); gl.attachShader(programa, fs); gl.linkProgram(programa);
    gl.deleteShader(vs); gl.deleteShader(fs);
    if (!gl.getProgramParameter(programa, gl.LINK_STATUS)) { gl.deleteProgram(programa); return null; }
    const buffer = gl.createBuffer();
    if (!buffer) { gl.deleteProgram(programa); return null; }
    const campos = ['posicao', 'cor', 'luz'].map(nome => gl.getAttribLocation(programa, nome));
    if (campos.some(campo => campo < 0)) { gl.deleteBuffer(buffer); gl.deleteProgram(programa); return null; }
    canvas.addEventListener('webglcontextlost', () => { perdido = true; if (aoPerderContexto) aoPerderContexto(); });
    function renderizar(celulas, referencia, maximo, fixo, diasBase = 10) {
      if (perdido || gl.isContextLost()) return false;
      try {
        const vertices = [];
        for (const celula of celulas) {
          for (const indice of [0, 1, 2, 0, 2, 3]) {
            const p = celula.pontos[indice], y = p.reducao / 100, x = p.dias / 30;
            const dzdx = referencia / maximo * (30 / diasBase) * (1 - fixo) * (1 - y);
            const dzdy = -referencia / maximo * (fixo + (30 / diasBase) * (1 - fixo) * x);
            const normal = Math.hypot(dzdx, dzdy, 1);
            const luz = Math.max(0, (-.3 * dzdx + .4 * dzdy + .866) / normal);
            vertices.push(p.x / 450 - 1, 1 - p.y / 270, -p.profundidade * .5,
              celula.rgb[0] / 255, celula.rgb[1] / 255, celula.rgb[2] / 255, luz);
          }
        }
        gl.viewport(0, 0, canvas.width, canvas.height); gl.clearColor(0, 0, 0, 0);
        gl.enable(gl.DEPTH_TEST); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
        gl.useProgram(programa); gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
        gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(vertices), gl.DYNAMIC_DRAW);
        campos.forEach((campo, indice) => {
          gl.enableVertexAttribArray(campo);
          gl.vertexAttribPointer(campo, indice === 2 ? 1 : 3, gl.FLOAT, false, 28, [0, 12, 24][indice]);
        });
        gl.drawArrays(gl.TRIANGLES, 0, vertices.length / 7);
        return gl.getError() === gl.NO_ERROR;
      } catch (_) { return false; }
    }
    return {canvas, renderizar};
  }
  const api = {criarRenderer};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else raiz.SauronMGMGL = api;
})(typeof window === 'undefined' ? globalThis : window);
