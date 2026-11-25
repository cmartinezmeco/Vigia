/* Asistente: respuestas, IA del servidor y ventana de chat. */
/* ---------------------------------------------------------------- copilot (local, sin red) */
const SUG = ['¿Qué tengo que mirar primero?', '¿Qué pasa con el Delivery en España?', '¿Quién está mejorando?', '¿Quién pierde ventas poco a poco?', 'Resume la semana para mi jefe', 'Simula 4 semanas más'];
const abiertasEn = dia => D.todas.filter(x => x[4] <= dia && x[3] >= dia).map(x => ({ id: x[0], rid: x[1], t0: x[2], t1: x[3], td: x[4], sc: x[5], dir: x[7], imp: x[8], tipo: x[9], canal: x[10] }));
const PRIMERO = /primero|urgente|mirar|prioridad|hoy|primeiro|prioridade|hoje|prima|priorita|oggi|first|priority|today|urgent/;
const SIMULA = /simula|esperar|no hacemos|aspett|wait|do nothing|nao fizermos|non facciamo/;
const CANALES_RE = /delivery|sala|drive|llevar|levar|asporto|takeaway|dine|consegna|entrega/;
function responder(q, actual) {
  const s = sinTilde(q), id = (q.match(/A\d{5}/) || [])[0];
  if (/correo|gerente|email|e-mail|mail|gestore|manager/.test(s)) { const a = POR_ID.get(id) || actual || ABIERTAS[0] || TOP[0]; return { txt: 'Te dejo un borrador:\n\n' + correo(a), cards: [], copiar: correo(a) }; }
  if (/por que|porque|causa|motivo|perche|why|reason/.test(s) && (actual || POR_ID.get(id))) { const a = POR_ID.get(id) || actual; return { txt: `Lo que encaja con los datos: la variación viene sobre todo de ${Math.abs(a.tickets_pct ?? 0) > Math.abs(a.ticket_medio_pct ?? 0) ? `el número de tickets (${pct(a.tickets_pct)}), no del gasto por cliente (${pct(a.ticket_medio_pct)})` : `el ticket medio (${pct(a.ticket_medio_pct)}), no del número de clientes (${pct(a.tickets_pct)})`}. Los locales comparables se movieron ${pct(a.comparables_pct)} y eso ya está descontado. Por dónde empezar: ${a.recomendacion}`, cards: [] }; }
  if (/antes|historial|otras veces|aconteceu|successo|prima d|before|history|happened/.test(s) && actual) return { txt: `${actual.restaurante} ha tenido ${actual.alertas_previas_12m} alertas en los últimos 12 meses.`, cards: TOP.filter(a => a.restaurante_id === actual.restaurante_id && a !== actual) };
  if (id && POR_ID.get(id)) { const a = POR_ID.get(id); return { txt: a.explicacion + '\n\nQué revisar: ' + a.recomendacion, cards: [a] }; }
  const rest = D.rest.find(r => s.includes(sinTilde(r.n)));
  if (rest) {
    const al = TOP.filter(a => a.restaurante_id === rest.id), ab = al.filter(a => a.estado === 'abierta');
    return { txt: `${rest.n} (${MARCA_N[rest.m]}, ${rest.prov}) va ${pct(rest.m4)} frente a su nivel en las últimas 4 semanas. ` + (ab.length ? `Tiene ${ab.length === 1 ? 'una alerta abierta' : ab.length + ' alertas abiertas'}:` : al.length ? 'No tiene alertas abiertas; estas son las últimas importantes:' : 'No tiene alertas prioritarias recientes.'), cards: (ab.length ? ab : al).slice(0, 3) };
  }
  const reg = REGIONES.find(g => s.includes(sinTilde(g.n)));
  if (reg && !CANALES_RE.test(s)) return { txt: `${reg.n}: ${reg.k} locales, ${pct(reg.m4)} frente a su nivel en 4 semanas. ${reg.ab ? reg.ab + ' con alerta abierta.' : 'Ninguno con alerta abierta.'}`, cards: TOP.filter(a => a.provincia === reg.n).slice(0, 3) };
  if (PRIMERO.test(s) && !ABIERTAS.length) return { txt: `Ahora mismo no hay alertas abiertas: la red está en su nivel (${pct(red4)} en cuatro semanas). Las últimas cerradas siguen en Alertas.`, cards: TOP.slice(0, 3) };
  if (PRIMERO.test(s)) return { txt: `Empieza por estas ${ABIERTAS.length}, ordenadas por prioridad. La primera, ${ABIERTAS[0].restaurante} (${ABIERTAS[0].canal}), lleva ${ABIERTAS[0].dias} días y acumula ${eur(ABIERTAS[0].impacto_eur)}.`, cards: ABIERTAS };
  if (CANALES_RE.test(s)) {
    const canal = /delivery|consegna|entrega/.test(s) ? 'Delivery' : /sala|dine/.test(s) ? 'Sala' : /drive/.test(s) ? 'Drive' : 'Para llevar';
    const pais = /portugal|portogallo/.test(s) ? 'PT' : /italia|italy/.test(s) ? 'IT' : /espana|espanha|spagna|spain/.test(s) ? 'ES' : null;
    const ab = abiertasEn(D.hoy).filter(a => a.canal === canal && (!pais || (REST.get(a.rid) || {}).pais === pais));
    return { txt: ab.length ? `${canal}${pais ? ' en ' + PAIS[pais] : ''}: ${ab.length === 1 ? 'hay una alerta abierta' : 'hay ' + ab.length + ' alertas abiertas'}.` : `${canal}${pais ? ' en ' + PAIS[pais] : ''}: ahora mismo no hay ninguna alerta abierta. El canal está en su nivel.`, cards: TOP.filter(a => a.canal === canal && a.estado === 'abierta' && (!pais || a.pais === pais)) };
  }
  if (SIMULA.test(s)) return { txt: `Si las ${caidasAb.length} caídas abiertas siguen igual, en 4 semanas se dejarían de vender ${eur(ritmoCaidas * 4)} más, sobre los ${eur(sumCaidas)} ya perdidos.`, cards: caidasAb };
  if (/mejora|sube|subida|positiv|crece|melhor|miglior|improv|better|rising|grow/.test(s)) { const r = D.rest.slice().sort((a, b) => (b.m4 ?? 0) - (a.m4 ?? 0)).slice(0, 3); return { txt: `Los que más mejoran en 4 semanas: ${r.map(x => `${x.n} (${pct(x.m4)})`).join(', ')}.`, cards: TOP.filter(a => a.impacto_eur > 0 && a.estado === 'abierta') }; }
  if (/poco a poco|pouco a pouco|tendencia|tendenza|lento|gradual|slow|little by little|trend/.test(s)) { const c = TOP.filter(a => a.tipo_alerta === 'cambio_tendencia'); return { txt: `${c.length} restaurantes pierden ventas poco a poco (cambio de tendencia) entre las alertas prioritarias. Son las más difíciles de ver a ojo:`, cards: c.slice(0, 4) }; }
  if (/semana|resum|jefe|informe|chefe|relatorio|settimana|riassum|capo|rapporto|week|summar|boss|report/.test(s)) return { txt: textoInforme(), cards: [], copiar: textoInforme() };
  return { txt: 'Puedo responder sobre alertas, restaurantes, regiones, canales o la red completa. Prueba con una de estas:', cards: [], sug: true };
}

/* con IA en el servidor responde la IA; si no hay o falla, la respuesta se arma en el navegador con los mismos datos */
async function responderIA(q, actual) {
  if (!SRV.ia) return responder(q, actual);
  try {
    const r = await api('/api/copilot', { pregunta: q, alerta_id: actual ? actual.alerta_id : '' });
    return { txt: r.texto + (r.aviso ? '\n\n' + r.aviso : ''), cards: (r.alertas || []).map(id => POR_ID.get(id)).filter(Boolean).slice(0, 6), ia: r.origen === 'ia' };
  } catch (e) { return responder(q, actual); }
}
const esperar = ms => new Promise(r => setTimeout(r, ms));
const pieRespuesta = R => R.ia ? 'Redactado por la IA · cifras comprobadas por el motor' : 'Cifras de Vigía, comprobadas';

/* ---------------------------------------------------------------- bot: círculo animado que se despliega en un chat
   o = { abrir(id), filtrar(f, q) -> bool, nombre, lema, placeholder } */
function animarBot(btn) {
  const robot = $('.bot-robot', btn);
  const movimientoReducido = matchMedia('(prefers-reduced-motion: reduce)');
  const reposo = () => delete robot.dataset.gesto;
  const gestos = [['saludo', 3000], ['batido', 4000]];
  let temporizador, siguiente = 0;
  const programar = () => {
    clearTimeout(temporizador);
    reposo();
    if (movimientoReducido.matches || document.hidden || btn.getAttribute('aria-expanded') === 'true') return;
    const [gesto, pausa] = gestos[siguiente];
    temporizador = setTimeout(() => {
      robot.dataset.gesto = gesto;
      siguiente = (siguiente + 1) % gestos.length;
    }, pausa);
  };
  robot.addEventListener('animationend', evento => {
    if (evento.animationName === 'botFila' || evento.animationName === 'botFilasBatido') programar();
  });
  document.addEventListener('visibilitychange', programar);
  movimientoReducido.addEventListener('change', programar);
  programar();
  return programar;
}
function montarBot(o = {}) {
  const raiz = document.createElement('div'); raiz.className = 'bot'; raiz.id = 'bot';
  raiz.innerHTML = `
    <section class="bot-panel" role="dialog" aria-label="Asistente de Vigía" aria-hidden="true">
      <header class="bot-cab"><span class="bot-mini"><span class="bot-robot" aria-hidden="true"></span></span><div><b>${esc(o.nombre || 'Vigía')}</b><small>${esc(o.lema || 'La IA redacta; las cifras salen del motor')}</small></div><button class="bot-x" aria-label="Cerrar">${ic('cerrar', 18)}</button></header>
      <div class="bot-msgs" aria-live="polite"></div>
      <div class="bot-sug"></div>
      <form class="bot-form"><label class="oculto" for="bot-in">Pregunta a Vigía</label><input id="bot-in" autocomplete="off" placeholder="${esc(o.placeholder || 'Pregunta o escribe para filtrar…')}"><button class="bot-env" aria-label="Enviar">${ic('enviar', 18)}</button></form>
    </section>
    <button class="bot-btn" aria-label="Abrir el asistente de Vigía" aria-expanded="false"><span class="bot-robot" aria-hidden="true"></span><span class="bot-aviso" hidden>${ABIERTAS.length}</span></button>`;
  document.body.appendChild(raiz);
  const btn = $('.bot-btn', raiz), panel = $('.bot-panel', raiz), msgs = $('.bot-msgs', raiz), inp = $('#bot-in', raiz), sug = $('.bot-sug', raiz);
  const programarGestos = animarBot(btn);
  const pintarSug = () => { sug.innerHTML = SUG.slice(0, 4).map(x => `<button class="chip-b" data-s="${esc(x)}">${esc(x)}</button>`).join(''); $$('[data-s]', sug).forEach(b => b.onclick = () => preguntar(b.dataset.s)); };
  msgs.innerHTML = `<div class="bm bot-m">Hola. Puedo contarte qué mirar primero, explicar una alerta, comparar regiones o preparar un correo. ${o.filtrar ? 'Si escribes algo como «BK de Madrid que caen», filtro la lista por ti.' : ''}<span class="bm-pie" data-pie-bot>${ic('ok', 11, 3)} Respuestas preparadas en el navegador con los datos de Vigía</span></div>`;
  pintarSug();
  SRV.listo.then(() => { const pie = $('[data-pie-bot]', raiz); if (pie && SRV.ia) pie.innerHTML = `${ic('chispa', 11)} IA conectada: redacta la IA y las cifras las comprueba el motor`; });
  const abrir = () => { raiz.classList.add('on'); btn.setAttribute('aria-expanded', 'true'); programarGestos(); panel.setAttribute('aria-hidden', 'false'); $('.bot-aviso', raiz).hidden = true; setTimeout(() => inp.focus(), 380); };
  const cerrar = () => { raiz.classList.remove('on'); btn.setAttribute('aria-expanded', 'false'); programarGestos(); panel.setAttribute('aria-hidden', 'true'); };
  btn.onclick = () => raiz.classList.contains('on') ? cerrar() : abrir();
  $('.bot-x', raiz).onclick = cerrar;
  function preguntar(q) {
    abrir(); if (!q) return;
    const f = filtroNatural(q);
    msgs.insertAdjacentHTML('beforeend', `<div class="bm yo">${esc(q)}</div>`); sug.hidden = true;
    if (o.filtrar && f.txt && !/[?¿]/.test(q) && !SIMULA.test(sinTilde(q)) && o.filtrar(f, q)) {
      msgs.insertAdjacentHTML('beforeend', `<div class="bm bot-m">Hecho: he filtrado la lista por <b>${esc(f.txt)}</b>.</div>`); msgs.scrollTop = 1e6; sonido(); return;
    }
    msgs.insertAdjacentHTML('beforeend', `<div class="bm bot-m" data-pens><span class="puntos-esc"><i></i><i></i><i></i></span></div>`); msgs.scrollTop = 1e6;
    Promise.all([responderIA(q, E.sel && POR_ID.get(E.sel)), esperar(MOV ? 650 : 0)]).then(([R]) => {
      const m = $('[data-pens]', msgs); m.dataset.origen = R.ia ? 'ia' : 'navegador'; m.removeAttribute('data-pens'); m.innerHTML = `<span class="bm-tx"></span>`;
      /* se traduce entera antes de escribirla: por trozos la traducción no la reconoce y se vería en español */
      const el = $('.bm-tx', m), pal = tr(R.txt).split(/(\s+)/); let k = 0;
      const fin = () => {
        m.insertAdjacentHTML('beforeend', (R.cards.length ? `<span class="bm-cards">${R.cards.map(a => `<button class="bm-card" data-a="${a.alerta_id}">${anillo(scoreDe(a), 30, 3.5)}<span><b>${esc(a.restaurante)} · ${esc(a.canal)}</b><small>${tipoTxt(a.tipo_alerta)}</small></span><em class="num" style="color:${colImp(a.impacto_eur)}">${eurK(a.impacto_eur)}</em></button>`).join('')}</span>` : '')
          + (R.copiar ? `<button class="chip-b bm-cop">${ic('copiar', 13)} Copiar</button>` : '') + (R.sug ? `<span class="bm-cards">${SUG.map(x => `<button class="chip-b" data-s2="${esc(x)}">${esc(x)}</button>`).join('')}</span>` : '') + `<span class="bm-pie">${ic('ok', 11, 3)} ${pieRespuesta(R)}</span>`);
        $$('[data-a]', m).forEach(b => b.onclick = () => { o.abrir && o.abrir(b.dataset.a); });
        $$('[data-s2]', m).forEach(b => b.onclick = () => preguntar(b.dataset.s2));
        const cp = $('.bm-cop', m); if (cp) cp.onclick = async () => { try { await navigator.clipboard.writeText(tr(R.copiar)); aviso('Copiado'); } catch (e) { aviso('No se pudo copiar desde aquí', null, 'cerrar'); } };
        msgs.scrollTop = 1e6;
      };
      if (!MOV) { el.textContent = R.txt; return fin(); }
      el.setAttribute('data-sin-traducir', '');
      const paso = () => { k = Math.min(pal.length, k + 3); el.textContent = pal.slice(0, k).join(''); msgs.scrollTop = 1e6; if (k < pal.length) setTimeout(paso, 16); else { el.removeAttribute('data-sin-traducir'); el.textContent = R.txt; fin(); } };
      paso();
    });
  }
  $('.bot-form', raiz).onsubmit = ev => { ev.preventDefault(); const q = inp.value.trim(); if (q) { inp.value = ''; preguntar(q); } };
  addEventListener('keydown', ev => {
    if (ev.key === 'Escape' && raiz.classList.contains('on')) cerrar();
    if (ev.key === '/' && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) { ev.preventDefault(); abrir(); }
  });
  return { abrir, cerrar, preguntar };
}
