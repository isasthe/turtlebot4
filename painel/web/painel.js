// Painel da missão: recebe o estado por SSE (/stream) e desenha cada parte da página.
'use strict';

const $ = (id) => document.getElementById(id);
const SVG = 'http://www.w3.org/2000/svg';
const CORES_ROBO = ['#2563eb', '#ea580c', '#16a34a', '#9333ea'];
const CORES_SETOR = ['#2563eb', '#ea580c', '#0891b2', '#7c3aed', '#db2777', '#65a30d'];
const NOMES_ESTADO = { nao_encontrado: 'não encontrado', localizado: 'localizado',
                       em_confirmacao: 'em confirmação', concluido: 'concluído' };

let estado = null;        // último instantâneo do servidor
let mapa = null;          // /mapa.json
let imagemMapa = null;    // canvas com o PGM já colorido
const corRobo = new Proxy({}, {   // robôs além da paleta: cor por índice (matiz)
  get: (t, nome) => t[nome] || (typeof nome === 'string' && estado && nome in estado.robos
    ? (t[nome] = `hsl(${(Object.keys(estado.robos).indexOf(nome) * 67) % 360} 65% 40%)`) : undefined) });
const ALTURA_MAXIMA = 520;   // px do mapa na tela

function el(tag, atributos = {}, ...filhos) {
  const svg = ['rect', 'text', 'svg'].includes(tag);
  const e = svg ? document.createElementNS(SVG, tag) : document.createElement(tag);
  for (const [k, v] of Object.entries(atributos)) {
    if (k === 'class') e.setAttribute('class', v);
    else if (k === 'style') e.style.cssText = v;
    else e.setAttribute(k, v);
  }
  for (const f of filhos) if (f !== null && f !== undefined) e.append(f);
  return e;
}

const mmss = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

// ---------- mapa ----------

async function carregarMapa() {
  mapa = await (await fetch('/mapa.json')).json();
  if (!mapa) return;
  mapa.robos.forEach((r, i) => { corRobo[r] = CORES_ROBO[i % CORES_ROBO.length]; });
  montarFiltro(mapa.robos);
  $('legenda').replaceChildren(...mapa.robos.flatMap((r) => [el('span', { class: 'ponto-cor', style: `background:${corRobo[r]}` }), r]),
    ' · ponto azul vazado = por buscar, cinza = buscado, × = fora da busca · objeto: anel tracejado = localizado, verde = concluído');
  if (mapa.pgm) imagemMapa = lerPgm(await (await fetch('/mapa.pgm')).arrayBuffer());
  if (estado) desenharTabelas(estado);   // as cores dos robôs vêm do mapa
  desenharMapa();
}

// PGM binário (P5) do map_server: livre em branco, ocupado em escuro, desconhecido em cinza.
function lerPgm(buffer) {
  const bytes = new Uint8Array(buffer);
  let pos = 0;
  const campos = [];
  while (campos.length < 4) {
    while (/\s/.test(String.fromCharCode(bytes[pos]))) pos++;
    if (bytes[pos] === 35) { while (bytes[pos] !== 10) pos++; continue; }   // comentário
    let palavra = '';
    while (!/\s/.test(String.fromCharCode(bytes[pos]))) palavra += String.fromCharCode(bytes[pos++]);
    campos.push(palavra);
  }
  pos++;
  const [, largura, altura] = campos.map(Number);
  const tela = el('canvas', { width: largura, height: altura });
  const ctx = tela.getContext('2d');
  const img = ctx.createImageData(largura, altura);
  for (let i = 0; i < largura * altura; i++) {
    const v = bytes[pos + i];
    const c = v >= 250 ? 250 : v <= 100 ? 40 : 205;
    img.data.set([c, c, c + (c === 205 ? 5 : 0), 255], i * 4);
  }
  ctx.putImageData(img, 0, 0);
  return tela;
}

function desenharMapa() {
  const tela = $('mapa');
  if (!mapa) { tela.height = 0; return; }
  // Recorte: setores com pontos na busca desta config, docas, robôs e objetos, com folga.
  // Numa busca só na sala (ensaio), o corredor fica de fora e a sala aparece grande.
  const e = estado || { buscados: [], robos: {}, objetos: {}, avistados: {} };
  const areas = new Set(mapa.pontos.filter((p) => p.busca).map((p) => p.area));
  const xs = [], ys = [];
  for (const s of mapa.setores) if (!areas.size || areas.has(s.nome)) { xs.push(...s.x); ys.push(...s.y); }
  for (const p of mapa.pontos) if (p.busca) { xs.push(p.x); ys.push(p.y); }   // o maze não tem setores
  const posicoes = [...mapa.docas, ...Object.values(e.objetos), ...Object.values(e.avistados)]
    .filter((p) => p.x !== null && p.x !== undefined).map((p) => [p.x, p.y]);
  for (const r of Object.values(e.robos)) if (r.pose) posicoes.push(r.pose);
  for (const [x, y] of posicoes) { xs.push(x); ys.push(y); }
  const [x0, x1, y0, y1] = [Math.min(...xs) - 1, Math.max(...xs) + 2.5, Math.min(...ys) - 1, Math.max(...ys) + 1];
  // Escala pela largura do cartão, sem passar de ALTURA_MAXIMA; sobra lateral fica centrada.
  const largura = tela.parentElement.clientWidth || 800;
  const escala = Math.min(largura / (x1 - x0), ALTURA_MAXIMA / (y1 - y0));
  const altura = (y1 - y0) * escala, margem = (largura - (x1 - x0) * escala) / 2;
  tela.width = largura * devicePixelRatio;
  tela.height = altura * devicePixelRatio;
  tela.style.height = `${altura}px`;
  const ctx = tela.getContext('2d');
  ctx.setTransform(devicePixelRatio, 0, 0, devicePixelRatio, margem * devicePixelRatio, 0);
  const px = (x, y) => [(x - x0) * escala, (y1 - y) * escala];

  if (imagemMapa) {
    const [ox, oy] = mapa.origem, res = mapa.resolucao, h = imagemMapa.height;
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(imagemMapa, (x0 - ox) / res, h - (y1 - oy) / res, (x1 - x0) / res, (y1 - y0) / res,
                  0, 0, (x1 - x0) * escala, altura);
  }
  const buscados = new Set(e.buscados.map((b) => `${b.x.toFixed(2)},${b.y.toFixed(2)}`));
  const foiBuscado = (p) => buscados.has(`${p.x.toFixed(2)},${p.y.toFixed(2)}`);

  // Setores com a cobertura: pontos já buscados sobre os pontos da busca.
  mapa.setores.forEach((s, i) => {
    const cor = CORES_SETOR[i % CORES_SETOR.length];
    const seus = mapa.pontos.filter((p) => p.area === s.nome && p.busca);
    const cobertura = seus.length ? seus.filter(foiBuscado).length / seus.length : 0;
    const [a, b] = px(s.x[0], s.y[1]), [c, d] = px(s.x[1], s.y[0]);
    ctx.fillStyle = cor + Math.round(20 + cobertura * 60).toString(16).padStart(2, '0');
    ctx.fillRect(a, b, c - a, d - b);
    ctx.strokeStyle = cor; ctx.lineWidth = 2; ctx.strokeRect(a, b, c - a, d - b);
    rotulo(ctx, seus.length ? `${s.nome} · ${Math.round(cobertura * 100)}% coberta` : s.nome, a + 4, b + 14, cor);
  });
  // Pontos: azul vazado = por buscar; cinza cheio = já buscado; × = fora da busca desta config.
  for (const p of mapa.pontos) {
    const [u, v] = px(p.x, p.y);
    ctx.lineWidth = 1.5;
    if (!p.busca) { ctx.strokeStyle = '#9ca3af'; xis(ctx, u, v, 3); continue; }
    ctx.beginPath(); ctx.arc(u, v, 3.5, 0, 2 * Math.PI);
    if (foiBuscado(p)) { ctx.fillStyle = '#6b7280'; ctx.fill(); } else { ctx.strokeStyle = '#2563eb'; ctx.stroke(); }
  }
  for (const d of mapa.docas) {
    const [u, v] = px(d.x, d.y);
    ctx.fillStyle = '#15803d'; ctx.fillRect(u - 5, v - 5, 10, 10);
    rotulo(ctx, d.robo.replace('robot', ''), u + 7, v + 4, '#15803d', 11);   // docas a ~0,5 m: só o número
  }
  if (mapa.porta) {
    const [u, v] = px(...mapa.porta);
    ctx.fillStyle = '#b45309'; ctx.fillRect(u - 8, v - 2, 16, 4);
    rotulo(ctx, 'porta', u + 10, v + 4, '#b45309', 11);
  }
  // Objetos fora do pedido (avistados): losango cinza.
  for (const [nome, a] of Object.entries(e.avistados)) {
    if (a.x === null || a.x === undefined) continue;
    const [u, v] = px(a.x, a.y);
    ctx.fillStyle = '#9ca3af';
    ctx.beginPath(); ctx.moveTo(u, v - 6); ctx.lineTo(u + 6, v); ctx.lineTo(u, v + 6); ctx.lineTo(u - 6, v); ctx.fill();
    rotulo(ctx, `${nome} (fora do pedido)`, u + 8, v + 4, '#6b7280', 11);
  }
  // Objetos do pedido: anel tracejado = localizado ou em confirmação; verde cheio = concluído.
  for (const [nome, o] of Object.entries(e.objetos)) {
    if (o.x === null || o.x === undefined) continue;
    const [u, v] = px(o.x, o.y);
    const cor = o.estado === 'concluido' ? '#16a34a' : o.estado === 'em_confirmacao' ? '#2563eb' : '#d97706';
    ctx.strokeStyle = cor; ctx.lineWidth = 3;
    ctx.setLineDash(o.estado === 'concluido' ? [] : [5, 4]);
    ctx.beginPath(); ctx.arc(u, v, 10, 0, 2 * Math.PI); ctx.stroke();
    ctx.setLineDash([]);
    if (o.estado === 'concluido') { ctx.fillStyle = cor + '55'; ctx.fill(); }
    rotulo(ctx, nome, u + 13, v + 4, cor, 12);
  }
  // Robôs: linha tracejada até o alvo da tarefa, círculo com a direção e "robô · fase".
  for (const [nome, r] of Object.entries(e.robos)) {
    if (!r.pose) continue;
    const cor = corRobo[nome] || '#111';
    const [u, v] = px(...r.pose);
    if (r.alvo) {
      const [a, b] = px(...r.alvo);
      ctx.strokeStyle = cor; ctx.lineWidth = 1.5; ctx.setLineDash([4, 4]);
      ctx.beginPath(); ctx.moveTo(u, v); ctx.lineTo(a, b); ctx.stroke(); ctx.setLineDash([]);
      xis(ctx, a, b, 4);
    }
    // Pose antiga (PA5): robô em movimento sem amcl_pose há mais de 3 s, desenhado cinza e tracejado.
    ctx.fillStyle = r.pose_antiga ? '#9ca3af' : cor; ctx.beginPath(); ctx.arc(u, v, 8, 0, 2 * Math.PI); ctx.fill();
    ctx.strokeStyle = r.pose_antiga ? cor : '#fff'; ctx.lineWidth = 2;
    if (r.pose_antiga) ctx.setLineDash([3, 3]);
    ctx.stroke(); ctx.setLineDash([]);
    if (r.yaw !== null && r.yaw !== undefined) {
      const ang = (r.yaw * Math.PI) / 180;
      ctx.beginPath(); ctx.moveTo(u, v); ctx.lineTo(u + 14 * Math.cos(ang), v - 14 * Math.sin(ang)); ctx.stroke();
    }
    const sufixo = r.pose_antiga ? ` · sem pose há ${Math.round(r.idade)} s` : '';
    rotulo(ctx, (r.fase ? `${nome} · ${r.fase}` : nome) + sufixo, u + 11, v - 9, cor, 12, true);
  }
}

function rotulo(ctx, texto, u, v, cor, tamanho = 12, fundo = false) {
  ctx.font = `600 ${tamanho}px system-ui, sans-serif`;
  if (fundo) {
    const w = ctx.measureText(texto).width;
    ctx.fillStyle = 'rgba(255,255,255,.85)'; ctx.fillRect(u - 2, v - tamanho, w + 4, tamanho + 4);
  }
  ctx.fillStyle = cor; ctx.fillText(texto, u, v);
}

function xis(ctx, u, v, r) {
  ctx.beginPath(); ctx.moveTo(u - r, v - r); ctx.lineTo(u + r, v + r); ctx.moveTo(u + r, v - r); ctx.lineTo(u - r, v + r);
  ctx.stroke();
}

// ---------- cabeçalho, tabelas, conversa e decisões ----------

function desenharCabecalho(e, modelo) {
  const m = e.missao;
  $('pedido').textContent = m.iniciada
    ? `Pedido: "${m.pedido}" · decorrido ${mmss(m.t - (m.inicio_t || 0))} de ${mmss(m.limite || 0)}`
    : 'Aguardando o pedido';
  $('restante').textContent = m.restante === null ? '—' : mmss(m.restante);
  $('concluidos').textContent = m.total ? `${m.concluidos}/${m.total}` : '—';
  $('coordenador').textContent = !m.estrategia ? '—' : m.estrategia === 'llm' ? 'LLM' : `Regras (${m.estrategia})`;
  $('modelo').textContent = `modelo: ${modelo || (e.modo === 'reprodução' ? '— (reprodução)' : 'LLM fora do ar')}`;
  $('modo').textContent = e.modo === 'reprodução' ? `reprodução: ${e.registro}` : 'ao vivo';
  $('modo').className = e.modo === 'reprodução' ? 'selo reproducao' : 'selo';
  const fim = $('fim');
  fim.hidden = !m.fim;
  if (m.fim) {
    fim.className = m.fim.valido ? 'faixa' : 'faixa invalida';
    fim.textContent = `Missão encerrada ${m.fim.valido ? '(válida)' : '(inválida)'} em ${mmss(m.fim.duracao || 0)}: `
      + `concluídos ${(m.fim.concluidos || []).join(', ') || 'nenhum'}; acoplados ${(m.fim.acoplados || []).join(', ') || 'nenhum'}.`;
  }
}

function desenharTabelas(e) {
  const robos = $('tabela-robos');
  robos.replaceChildren(...Object.entries(e.robos).map(([nome, r]) => el('tr', r.pose_antiga ? { class: 'robo-sem-pose' } : {},
    el('td', {}, el('span', { class: 'bolinha', style: `background:${corRobo[nome] || '#111'}` }), nome,
      r.idade !== null && r.idade !== undefined
        ? el('div', { class: 'sutil' }, r.pose_antiga ? `sem pose há ${Math.round(r.idade)} s` : `pose há ${Math.round(r.idade)} s`) : null),
    el('td', {}, r.fase === 'falha' ? el('span', { class: 'pilula falha' }, 'falha') : (r.fase || '—'),
      r.fase === 'falha' ? el('div', { class: 'motivo-falha' }, [r.falha, r.aviso].filter(Boolean).join(' — ')) : null),
    el('td', {}, r.tarefa || '—'), el('td', {}, r.area || '—'))));
  const objetos = $('tabela-objetos');
  objetos.replaceChildren(...Object.entries(e.objetos).map(([nome, o]) => el('tr', {},
    el('td', {}, nome),
    el('td', {}, el('span', { class: `pilula ${o.estado}` }, NOMES_ESTADO[o.estado] || o.estado)),
    el('td', {}, o.achou || '—'),
    el('td', {}, o.sem_confirmacao ? 'sem confirmação (um robô)' : o.confirmou || (o.verificador ? `${o.verificador}…` : '—')))));
  const fora = Object.entries(e.avistados).map(([n, a]) => `${n} (${a.robo}${a.lugar ? ', ' + a.lugar : ''})`);
  $('avistados').textContent = fora.length ? `Vistos fora do pedido: ${fora.join('; ')}` : '';
}

// A conversa vem do painel e não recomeça a cada rodada (15/12): hora do relógio ao vivo, `t` na reprodução;
// a resposta diz quem entendeu a frase (código ou LLM); mensagem não entregue fica marcada.
let chatDesenhado = '';
function rotuloMsg(m) {
  const quando = m.hora || (m.t !== undefined && m.t !== null ? mmss(m.t) : '');
  if (m.de === 'sistema') return [`coordenador${m.origem ? ' · ' + m.origem : ''}`, quando].filter(Boolean).join(' · ');
  if (m.de === 'operador') return [m.entregue === false ? 'não entregue' : '', quando].filter(Boolean).join(' · ');
  return quando;
}
function desenharChat(e) {
  const ultima = e.chat.at(-1);
  const chave = `${e.chat.length}|${ultima?.hora}|${ultima?.texto}`;
  if (chave === chatDesenhado) return;
  chatDesenhado = chave;
  const caixa = $('chat');
  caixa.replaceChildren(...e.chat.map((m) => el('div', {
    class: `msg ${m.de}${m.entregue === false ? ' nao-entregue' : ''}${m.separador ? ' separador' : ''}`,
  }, rotuloMsg(m) ? el('small', {}, rotuloMsg(m)) : null, m.texto)));
  caixa.scrollTop = caixa.scrollHeight;
}

function desenharVivo(e) {
  const reproducao = e.modo === 'reprodução';
  const vivo = e.vivo || {};
  const iniciada = e.missao.iniciada;
  // Prontidão: só até o pedido, e só ao vivo.
  const lista = $('prontidao');
  lista.hidden = reproducao || iniciada || !vivo.prontidao;
  if (!lista.hidden) {
    lista.replaceChildren(...vivo.prontidao.map((p) =>
      el('li', {}, `${p.ok === false ? '❌' : p.ok ? '✅' : '⏳'} ${p.item}${p.detalhe ? ' — ' + p.detalhe : ''}`)));
  }
  for (const id of ['texto', 'parar', 'desligar']) $(id).disabled = reproducao;
  $('form-chat').querySelector('button[type=submit]').disabled = reproducao;
  $('texto').placeholder = iniciada ? 'Ordem ou pergunta, ex.: robot2, vá até a sala leste'
    : 'Diga o que procurar, ex.: encontre a garrafa vermelha';
  $('nova-rodada').hidden = reproducao || !(e.missao.fim || vivo.rodada === 'terminada' || vivo.rodada === 'falhou');
  // PA8: escolha da visão antes do pedido e na nova rodada; Robô só com o passo `visao` ✅ de cada robô.
  $('escolha-visao').hidden = reproducao || !vivo.visao || (iniciada && $('nova-rodada').hidden);
  const visaoRobo = (vivo.ambiente || []).filter((i) => i.item.startsWith('visao: '));
  $('visao').querySelector('option[value=robo]').disabled = !visaoRobo.length || visaoRobo.some((i) => i.ok !== true);
  if (vivo.visao && document.activeElement !== $('visao')) $('visao').value = vivo.visao;
  $('aviso-chat').textContent = reproducao ? 'Reprodução de um registro: a conversa é só leitura.'
    : vivo.rodada_texto || '';
  const sugestoes = iniciada
    ? ['quanto tempo falta?', 'onde está o robot1?', 'voltem para as docas', 'parem todos']
    : ['encontre a garrafa vermelha', 'encontre a bola de vôlei e o cubo mágico'];
  const caixa = $('sugestoes');
  if (caixa.dataset.chave !== String(iniciada)) {
    caixa.dataset.chave = String(iniciada);
    caixa.replaceChildren(...sugestoes.map((s) => {
      const b = el('button', { type: 'button' }, s);
      b.onclick = () => { $('texto').value = s; $('texto').focus(); };
      return b;
    }));
  }
}

function montarFiltro(robos) {
  $('filtro-robo').replaceChildren(el('option', { value: '' }, 'todos os robôs'),
    ...robos.map((r) => el('option', { value: r }, r)));
  $('filtro-robo').onchange = () => estado && desenharDecisoes(estado, true);
  $('so-llm').onchange = () => estado && desenharDecisoes(estado, true);
}

let decisoesDesenhadas = '';
function desenharDecisoes(e, forcar = false) {
  const robo = $('filtro-robo').value, soLlm = $('so-llm').checked;
  const chave = `${e.decisoes.length}|${e.decisoes.at(-1)?.recusas.length}|${robo}|${soLlm}`;
  if (chave === decisoesDesenhadas && !forcar) return;
  decisoesDesenhadas = chave;
  const itens = e.decisoes.filter((d) => (!soLlm || d.tipo === 'llm')
    && (!robo || JSON.stringify(d.acoes).includes(robo) || d.recusas.some((r) => r.robo === robo)));
  $('decisoes').replaceChildren(...itens.slice(-80).reverse().map((d) => {
    const marca = { llm: 'LLM', erro: 'LLM fora', prioridade: 'LLM', recusa: 'regra', ignoradas: 'LLM' }[d.tipo];
    const gatilho = d.motivos.length ? ` · gatilho: ${d.motivos.join('; ')}` : '';
    return el('div', { class: `decisao ${d.tipo}` },
      el('div', { class: 'linha1' }, `${mmss(d.t)} `, el('span', { class: 'marca' }, marca),
        `${gatilho}${d.segundos !== null && d.segundos !== undefined ? ` · ${d.segundos} s` : ''}`),
      d.justificativa ? el('div', { class: 'justificativa' }, d.justificativa) : null,
      d.ordem ? el('div', { class: 'acoes' }, `ordem das áreas: ${d.ordem.join(' → ')}`) : null,
      d.acoes.length ? el('div', { class: 'acoes' }, d.acoes.join(', ')) : null,
      d.erro ? el('div', { class: 'recusa-linha' }, `erro: ${d.erro}`) : null,
      ...d.recusas.map((r) => el('div', { class: 'recusa-linha' },
        `${r.obsoleta ? 'obsoleta' : 'recusada'}: ${r.robo || ''} ${r.acao || ''}: ${r.motivo}`)));
  }));
}

// ---------- câmeras ----------

const cameras = {};

function montarCameras(robos) {
  const caixa = $('cameras');
  caixa.replaceChildren();
  for (const robo of robos) {
    const img = el('img', { src: `/camera/${robo}`, alt: `câmera do ${robo}` });
    const svg = el('svg', { viewBox: '0 0 640 640', preserveAspectRatio: 'xMidYMid meet' });
    const aviso = el('div', { class: 'aviso' }, 'sem imagem');
    const nome = el('span', { class: 'rotulo' }, robo);
    caixa.append(el('div', { class: 'camera' }, img, svg, aviso, nome));
    cameras[robo] = { img, svg, aviso, nome };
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
    cam.nome.textContent = `${robo} · ${c.fps} fps`;
    cam.svg.replaceChildren();
    for (const d of c.caixas) {
      const [u0, v0, u1, v1] = d.caixa;
      // Verde: entra na missão (cor conferida e posição no mapa); laranja: só detectado. Igual ao ver_deteccoes.py.
      const vale = (d.confere ?? true) && d.x_mapa !== null && d.x_mapa !== undefined;
      const cor = vale ? '#22c55e' : '#f59e0b';
      cam.svg.append(el('rect', { x: u0, y: v0, width: u1 - u0, height: v1 - v0, stroke: cor }));
      let texto = `${d.classe} ${d.confianca.toFixed(2)}`;
      if (d.x !== null && d.x !== undefined) texto += ` ${Math.hypot(d.x, d.y).toFixed(1)} m`;
      cam.svg.append(el('text', { x: u0, y: Math.max(18, v0 - 6), fill: cor }, texto));
    }
  }
}

// ---------- ações do operador ----------

async function enviar(caminho, corpo) {
  const r = await fetch(caminho, { method: 'POST', headers: { 'Content-Type': 'application/json' },
                                   body: JSON.stringify(corpo) });
  const dados = await r.json().catch(() => ({}));
  if (!dados.ok) $('aviso-chat').textContent = dados.erro || 'Não foi possível enviar.';
  return dados;
}

$('form-chat').onsubmit = async (ev) => {
  ev.preventDefault();
  const texto = $('texto').value.trim();
  if (!texto) return;
  $('texto').value = '';
  const dados = await enviar('/comando', { texto });
  if (!dados.ok && !$('texto').value) $('texto').value = texto;   // não entregue: o texto volta para reenviar
};
// Parar encerra a rodada (17/12): "parem todos" pelo chat o prazo desfazia em 0,2 s.
$('parar').onclick = () => enviar('/parar', {});
// Desligar (17/12): rodada, Nav2, painel e container isac-lab. A página cai junto com o painel.
$('desligar').onclick = async () => {
  if (!confirm('Desligar tudo (rodada, Nav2, painel e container)? Os robôs param onde estão.')) return;
  const dados = await enviar('/desligar', {});
  if (dados.ok) $('aviso-chat').textContent = dados.texto;
};
$('nova-rodada').onclick = () => enviar('/nova_rodada', { visao: $('visao').value });
$('visao').onchange = () => { if ($('nova-rodada').hidden) enviar('/nova_rodada', { visao: $('visao').value }); };

// ---------- ligação com o servidor ----------

let robosCamera = null;
const fluxo = new EventSource('/stream');
// Servidor encerrado (painel.sh --descer): a janela avisa em vez de parecer viva com dados velhos.
fluxo.onerror = () => {
  $('modo').textContent = 'painel encerrado: pode fechar esta janela';
  $('modo').className = 'selo reproducao';
};
fluxo.onopen = () => { $('modo').className = 'selo'; };
fluxo.onmessage = (ev) => {
  const pacote = JSON.parse(ev.data);
  if (pacote.estado) {
    estado = pacote.estado;
    desenharCabecalho(estado, pacote.modelo);
    desenharTabelas(estado);
    desenharChat(estado);
    desenharVivo(estado);
    desenharDecisoes(estado);
    desenharMapa();
  }
  // Sem a chave `cameras` (painel com --sem-cameras): o cartão some e nenhuma imagem é pedida.
  $('cartao-cameras').hidden = !pacote.cameras;
  if (!pacote.cameras) return;
  const robos = Object.keys(pacote.cameras);
  if (robos.join() !== robosCamera) { robosCamera = robos.join(); montarCameras(robos); }
  desenharCameras(pacote.cameras);
};

window.addEventListener('resize', desenharMapa);
carregarMapa();
