// Painel da missão: recebe o estado por SSE (/stream) e desenha cada parte da página.
'use strict';

const $ = (id) => document.getElementById(id);
const SVG = 'http://www.w3.org/2000/svg';

function elemento(tag, atributos = {}, texto = '') {
  const e = tag === 'rect' || tag === 'text' ? document.createElementNS(SVG, tag) : document.createElement(tag);
  for (const [k, v] of Object.entries(atributos)) e.setAttribute(k, v);
  if (texto) e.textContent = texto;
  return e;
}

// ---------- câmeras ----------
const cameras = {};

function montarCameras(robos) {
  const caixa = $('cameras');
  caixa.replaceChildren();
  for (const robo of robos) {
    const quadro = elemento('div', { class: 'camera' });
    const img = elemento('img', { src: `/camera/${robo}`, alt: `câmera do ${robo}` });
    const svg = document.createElementNS(SVG, 'svg');
    svg.setAttribute('viewBox', '0 0 640 640');
    svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
    const aviso = elemento('div', { class: 'aviso' }, 'sem imagem');
    const rotulo = elemento('span', { class: 'rotulo' }, robo);
    quadro.append(img, svg, aviso, rotulo);
    caixa.append(quadro);
    cameras[robo] = { img, svg, aviso, rotulo };
  }
}

function desenharCameras(resumo) {
  for (const [robo, c] of Object.entries(resumo)) {
    const cam = cameras[robo];
    if (!cam) continue;
    // As caixas usam os pixels da imagem (640x640 no passthrough da OAK-D).
    if (cam.img.naturalWidth) cam.svg.setAttribute('viewBox', `0 0 ${cam.img.naturalWidth} ${cam.img.naturalHeight}`);
    const parada = c.idade === null || c.idade > 3;
    cam.aviso.textContent = c.idade === null ? 'sem imagem' : `sem imagem há ${Math.round(c.idade)} s`;
    cam.aviso.style.display = parada ? 'flex' : 'none';
    cam.rotulo.textContent = `${robo} · ${c.fps} fps`;
    cam.svg.replaceChildren();
    for (const d of c.caixas) {
      const [u0, v0, u1, v1] = d.caixa;
      // Verde: entra na missão (cor conferida e posição no mapa); laranja: só detectado. Igual ao ver_deteccoes.py.
      const vale = (d.confere ?? true) && d.x_mapa !== null && d.x_mapa !== undefined;
      const cor = vale ? '#22c55e' : '#f59e0b';
      cam.svg.append(elemento('rect', { x: u0, y: v0, width: u1 - u0, height: v1 - v0, stroke: cor }));
      let texto = `${d.classe} ${d.confianca.toFixed(2)}`;
      if (d.x !== null && d.x !== undefined) texto += ` ${Math.hypot(d.x, d.y).toFixed(1)} m`;
      cam.svg.append(elemento('text', { x: u0, y: Math.max(18, v0 - 6), fill: cor }, texto));
    }
  }
}

// ---------- ligação com o servidor ----------
let montado = false;
const fonte = new EventSource('/stream');
fonte.onmessage = (ev) => {
  const p = JSON.parse(ev.data);
  if (!montado) { montarCameras(p.robos); montado = true; }
  desenharCameras(p.cameras);
};
