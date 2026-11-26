/* Asistente: el chat con herramientas del servidor (/api/copilot) y, sin servidor, respuestas del navegador. */
/* ---------------------------------------------------------------- sugerencias según la vista, el día y la alerta abierta */
const SUG_VISTA = {
  inicio: ['¿Qué tengo que mirar primero hoy?', '¿Y en domicilio?', '¿Dónde se concentran las alertas esta semana?', '¿Qué locales llevan semanas cayendo?'],
  alertas: ['¿Qué caídas de prioridad alta hay?', '¿Qué comunidad pierde más este mes?', '¿Qué pasa con el autoking?', '¿Qué significa la urgencia?'],
  red: ['¿Dónde se concentran las alertas este mes, por comunidad?', '¿Qué provincias pierden más?', '¿Hubo algún festivo ayer en Madrid?', '¿Qué zonas se están moviendo?'],
  tareas: ['¿Qué tareas tengo pendientes?', '¿Qué alertas de prioridad alta siguen abiertas?', '¿Qué significa la prioridad?', '¿Qué tengo que mirar primero hoy?'],
  ajustes: ['¿Qué significa lo habitual?', '¿Qué es un día compartido?', '¿Qué tengo que mirar primero hoy?', '¿Qué significa la urgencia?'],
};
const SUG_ALERTA = ['¿Por qué puede ser?', '¿Ha pasado antes aquí?', 'Compara sus canales', 'Redacta un correo al gerente'];
function sugerencias() {
  const a = E.sel && POR_ID.get(E.sel);
  const base = a ? SUG_ALERTA : SUG_VISTA[K.vista] || SUG_VISTA.inicio;
  return base.slice(0, 4);
}
const SUG = SUG_VISTA.inicio;

/* ---------------------------------------------------------------- respuestas del navegador (sin servidor)
   Solo lo que se puede contestar con los datos de la app: nada de marcas, países ni simulaciones. */
const abiertasEn = dia => D.todas.filter(x => x[4] <= dia && x[3] >= dia).map(x => ({ id: x[0], rid: x[1], t0: x[2], t1: x[3], td: x[4], sc: x[5], dir: x[7], imp: x[8], tipo: x[9], canal: x[10] }));
const PRIMERO = /primero|urgente|mirar|prioridad|hoy|primeiro|prioridade|hoje|prima|priorita|oggi|first|priority|today|urgent/;
const CANALES_RE = /domicilio|delivery|reparto|sala|autoking|drive|dine|consegna|entrega/;
const tarjetaEp = a => ({ alerta_id: a.alerta_id, restaurante: a.restaurante, canal: a.canal, impacto_eur: a.impacto_eur, sc: scoreDe(a), tipo: tipoTxt(a) });
function responder(q, actual) {
  const s = sinTilde(q), id = (q.match(/A\d{5}/) || [])[0], C = xs => xs.map(tarjetaEp);
  if (/correo|gerente|email|e-mail|mail|gestore|manager/.test(s)) { const a = POR_ID.get(id) || actual || ABIERTAS[0] || TOP[0]; return { txt: 'Te dejo un borrador:\n\n' + correo(a), cards: [], copiar: correo(a) }; }
  if (/por que|porque|causa|motivo|perche|why|reason/.test(s) && (actual || POR_ID.get(id))) { const a = POR_ID.get(id) || actual; return { txt: `Lo que encaja con los datos: la variación viene sobre todo de ${Math.abs(a.tickets_pct ?? 0) > Math.abs(a.ticket_medio_pct ?? 0) ? `el número de tickets (${pct(a.tickets_pct)}), no del gasto por cliente (${pct(a.ticket_medio_pct)})` : `el ticket medio (${pct(a.ticket_medio_pct)}), no del número de clientes (${pct(a.tickets_pct)})`}. La causa no se sabe: por dónde empezar, ${a.recomendacion}`, cards: [] }; }
  if (/antes|historial|otras veces|aconteceu|successo|prima d|before|history|happened/.test(s) && actual) return { txt: `${actual.restaurante} ha tenido ${actual.alertas_previas_12m || 0} alertas en los últimos 12 meses.`, cards: C(TOP.filter(a => a.restaurante_id === actual.restaurante_id && a !== actual)) };
  if (id && POR_ID.get(id)) { const a = POR_ID.get(id); return { txt: a.explicacion + '\n\nQué revisar: ' + a.recomendacion, cards: C([a]) }; }
  const rest = D.rest.find(r => s.includes(sinTilde(r.n)));
  if (rest) {
    const al = TOP.filter(a => a.restaurante_id === rest.id), ab = al.filter(a => a.estado === 'abierta');
    return { txt: `${etiquetaR(rest.id)} va ${pct(rest.m4)} frente a su nivel en las últimas 4 semanas. ` + (ab.length ? `Tiene ${ab.length === 1 ? 'una alerta abierta' : ab.length + ' alertas abiertas'}:` : al.length ? 'No tiene alertas abiertas; estas son las últimas importantes:' : 'No tiene alertas prioritarias recientes.'), cards: C((ab.length ? ab : al).slice(0, 3)) };
  }
  const reg = REGIONES.find(g => s.includes(sinTilde(g.n)));
  if (reg && !CANALES_RE.test(s)) return { txt: `${reg.n}: ${reg.k} locales, ${pct(reg.m4)} frente a su nivel en 4 semanas. ${reg.ab ? reg.ab + ' con alerta abierta.' : 'Ninguno con alerta abierta.'}`, cards: C(TOP.filter(a => a.provincia === reg.n).slice(0, 3)) };
  if (PRIMERO.test(s) && !ABIERTAS.length) return { txt: 'Ahora mismo no hay alertas abiertas. Las últimas cerradas siguen en Alertas.', cards: C(TOP.slice(0, 3)) };
  if (PRIMERO.test(s)) return { txt: `Empieza por estas ${ABIERTAS.length}, ordenadas por prioridad. La primera, ${ABIERTAS[0].restaurante} (${ABIERTAS[0].canal}), lleva ${ABIERTAS[0].dias} días y acumula ${eur(ABIERTAS[0].impacto_eur)}.`, cards: C(ABIERTAS.slice(0, 6)) };
  if (CANALES_RE.test(s)) {
    const canal = /domicilio|delivery|reparto|consegna|entrega/.test(s) ? 'Domicilio' : /sala|dine/.test(s) ? 'Sala' : 'Autoking';
    const pv = buscaLugar(s, PROVS), donde = canal + (pv ? ' en ' + pv : '');
    const ab = abiertasEn(D.hoy).filter(a => a.canal === canal && (!pv || (REST.get(a.rid) || {}).prov === pv));
    return { txt: ab.length ? `${donde}: ${ab.length === 1 ? 'hay una alerta abierta' : 'hay ' + ab.length + ' alertas abiertas'}.` : `${donde}: ahora mismo no hay ninguna alerta abierta. El canal está en su nivel.`, cards: C(TOP.filter(a => a.canal === canal && a.estado === 'abierta' && (!pv || a.provincia === pv)).slice(0, 6)) };
  }
  if (/semana|resum|jefe|informe|chefe|relatorio|settimana|riassum|capo|rapporto|week|summar|boss|report/.test(s)) return { txt: textoInforme(), cards: [], copiar: textoInforme() };
  return { txt: 'Puedo responder sobre alertas, restaurantes, regiones o canales. Prueba con una de estas:', cards: [], sug: true };
}

/* ---------------------------------------------------------------- el chat del servidor
   Con `vigia servir` pregunta a /api/copilot: el servidor consulta los datos con herramientas, recuerda la conversación
   y comprueba las cifras. Devuelve qué consultó, si lo redactó la IA o una plantilla, tarjetas y, a veces, un gráfico.
   Sin servidor o sin el histórico de la simulación, responde el navegador con los datos de la app. */
const ESPERA_CHAT = 60000;
const HERR_TXT = { resumen_dia: 'Resumen del día', buscar_alertas: 'Buscar alertas', detalle_alerta: 'Detalle de la alerta', serie_restaurante: 'Serie del restaurante', comparar_restaurantes: 'Comparar restaurantes', comparar_canales: 'Comparar canales', ranking: 'Ranking', estado_calendario: 'Calendario', definir_termino: 'Qué significa', buscar_cambios: 'Cambios y zonas', estado_red: 'La red', patrones_dia: 'Patrones y lo que más mueve', dias_compartidos: 'Días compartidos', mis_tareas: 'Tus tareas' };
const ARG_TXT = { canal: v => canalTxt(v), tipo: v => ({ caida: 'caídas', subida: 'subidas', cambio_nivel: 'de nivel', cambio_tendencia: 'de tendencia', movimiento_zona: 'zonas' })[v] || v, sentido: v => v === 'caida' ? 'caen' : 'suben', estado: v => ({ pend: 'pendientes', curso: 'en curso', hecho: 'hechas' })[v] || v, semanas: v => `${v} semanas`, orden: v => v === 'peor' ? 'peores primero' : 'mejores primero', prioridad: v => 'prioridad ' + v, restaurante: v => v, restaurantes: v => v.join(', '), agrupar: v => ({ red: 'toda la red', tipologia: 'por tipo de local' })[v] || 'por ' + v, por: v => ({ alertas: 'nº de alertas', perdido: 'euros perdidos', ganado: 'euros ganados' })[v] || v, dias: v => `${v} días`, desde: v => 'desde el ' + fecha(idxF(v)), hasta: v => 'hasta el ' + fecha(idxF(v)), fecha: v => fecha(idxF(v)), provincia: v => v, comunidad: v => v, termino: v => String(v).replace(/_/g, ' '), alerta_id: v => v };
const herrTxt = h => HERR_TXT[h.nombre] + (() => { const a = Object.entries(h.argumentos || {}).filter(([k]) => ARG_TXT[k] && k !== 'limite').map(([k, v]) => ARG_TXT[k](v)); return a.length ? ` (${a.join(' · ')})` : ''; })();
const tarjetaAPI = t => ({ alerta_id: t.alerta_id, restaurante: (REST.get(t.restaurante_id) || {}).n || t.restaurante_id, canal: canalTxt(t.canal), impacto_eur: t.impacto_eur, sc: Math.round(t.prioridad_puntos), tipo: t.tipo === 'caida' ? 'Caída' : 'Subida', fecha: t.fecha, api: t });
const CHAT = { hist: [] };                            /* la conversación del asistente: memoria para «¿y en domicilio?» */
async function responderIA(q, actual, o = {}) {
  if (/correo|gerente|email|e-mail|gestore|manager/.test(sinTilde(q)) && (actual || ABIERTAS.length)) return responder(q, actual);
  await DIA.listo;
  if (DIA.api) {
    const ctl = new AbortController(), tm = setTimeout(() => ctl.abort(), ESPERA_CHAT);
    const id = actual && /^R\d{3}-(sala|domicilio|autoking)-\d{8}$/.test(actual.alerta_id) ? actual.alerta_id : undefined;
    try {
      const r = await fetch('/api/copilot', { method: 'POST', headers: { 'Content-Type': 'application/json' }, signal: ctl.signal,
        body: JSON.stringify({ fecha: DIA.fecha || undefined, pregunta: q, alerta_id: id, idioma: IDI, historial: o.historial || [],
          tareas: (E.tareas || []).map(t => ({ texto: t.txt, estado: t.estado, alerta_id: t.alerta || null })) }) });
      const j = await r.json().catch(() => ({}));
      if (!r.ok) return { txt: j.error || 'Vigía no ha podido responder a esa pregunta.', cards: [], estado: 'error', aviso: j.que_hacer };
      const tiempo = /Timeout/.test(j.aviso || '');
      return { txt: numEs(j.texto), cards: (j.tarjetas || []).map(tarjetaAPI), ia: j.origen === 'ia', herr: j.herramientas || [], grafico: j.grafico,
        aviso: j.origen === 'ia' ? null : j.aviso, estado: tiempo ? 'tiempo' : j.aviso && /no disponible/.test(j.aviso) ? 'sin_ia' : null };
    } catch (e) {
      const R = responder(q, actual);
      return { ...R, estado: e.name === 'AbortError' ? 'tiempo' : 'sin_red' };
    } finally { clearTimeout(tm); }
  }
  if (!SRV.ia) return responder(q, actual);
  try {
    const r = await api('/api/interfaz/copilot', { pregunta: q, alerta_id: actual ? actual.alerta_id : '' });
    return { txt: r.texto + (r.aviso ? '\n\n' + r.aviso : ''), cards: (r.alertas || []).map(id => POR_ID.get(id)).filter(Boolean).slice(0, 6).map(tarjetaEp), ia: r.origen === 'ia' };
  } catch (e) { return { ...responder(q, actual), estado: 'sin_red' }; }
}
const esperar = ms => new Promise(r => setTimeout(r, ms));
const pieRespuesta = R => R.ia ? 'Redactado por la IA · cifras comprobadas por el motor' : R.herr ? 'Respuesta estándar de Vigía, sin IA · cifras del motor' : 'Cifras de Vigía, comprobadas';
const ESTADOS = { sin_red: 'Sin conexión con Vigía: te contesto con los datos que tengo en el navegador.', tiempo: 'La consulta ha tardado demasiado. Te dejo la respuesta estándar; prueba con una pregunta más concreta.', sin_ia: 'La IA no está disponible ahora: respuesta estándar de Vigía.', error: '' };
/* abrir una tarjeta: las de la API traen su alerta del contrato; las del navegador, el episodio de la app */
const abrirTarjeta = (c, el) => c && c.api ? abrirAlertaAPI(c.api, el) : c && abrirAlerta(c.alerta_id, el);

/* El gráfico que devuelve una herramienta: línea (ventas frente a lo habitual) o barras (ranking), con sus etiquetas
   y valores escritos: se lee sin depender del color. Las barras son además una tabla pequeña. */
function graficoChat(g) {
  if (!g || !g.series || !g.series.length || !g.etiquetas || !g.etiquetas.length) return '';
  const fmt = v => v == null ? '—' : g.unidad === '€' ? eur(v) : g.unidad === '%' ? pct(v) : sep(v);
  if (g.tipo === 'barras') {
    const s = g.series[0], max = Math.max(1, ...s.valores.map(v => Math.abs(v ?? 0)));
    return `<span class="bm-graf"><b class="bm-gt">${esc(g.titulo)}</b><span class="bm-tabla" role="table">${g.etiquetas.slice(0, 10).map((e, i) => `<span class="bm-fila" role="row"><span role="cell">${esc(e)}</span><span class="bm-barra" aria-hidden="true"><i class="${(s.valores[i] ?? 0) < 0 ? 'neg' : ''}" style="width:${(Math.abs(s.valores[i] ?? 0) / max * 100).toFixed(1)}%"></i></span><b class="num" role="cell">${fmt(s.valores[i])}</b></span>`).join('')}</span></span>`;
  }
  const W = 300, H = 110, todos = g.series.flatMap(s => s.valores).filter(v => v != null), lo = Math.min(0, ...todos), hi = Math.max(...todos) * 1.08 || 1, N = g.etiquetas.length;
  const X = i => 6 + i * (W - 12) / Math.max(1, N - 1), Y = v => H - 6 - (v - lo) / (hi - lo) * (H - 14);
  const ruta = vs => { let d = '', on = false; vs.forEach((v, i) => { if (v == null) { on = false; return; } d += (on ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(v).toFixed(1); on = true; }); return d; };
  const fechas = g.etiquetas.map(e => /^\d{4}-\d{2}-\d{2}$/.test(e) ? fecha(idxF(e)) : e);
  return `<span class="bm-graf"><b class="bm-gt">${esc(g.titulo)}</b><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(g.titulo)}">${g.series.map((s, k) => `<path class="bm-l${k ? ' esp' : ''}" d="${ruta(s.valores)}"/>`).join('')}</svg>
    <span class="bm-gx"><span>${esc(fechas[0])}</span><span>${esc(fechas[N - 1])}</span></span>
    <span class="bm-gley">${g.series.map((s, k) => `<span><i class="${k ? 'esp' : ''}"></i>${esc(s.nombre)} · último ${fmt(s.valores[s.valores.length - 1])}</span>`).join('')}</span></span>`;
}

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
      <header class="bot-cab"><span class="bot-mini"><span class="bot-robot" aria-hidden="true"></span></span><div><b>${esc(o.nombre || 'Vigía')}</b><small>${esc(o.lema || 'La IA redacta; las cifras salen del motor')}</small></div><button class="bot-nuevo" type="button" aria-label="Empezar una conversación nueva" title="Empezar de nuevo">${ic('volver', 16)}</button><button class="bot-x" aria-label="Cerrar">${ic('cerrar', 18)}</button></header>
      <div class="bot-msgs" aria-live="polite"></div>
      <div class="bot-sug"></div>
      <form class="bot-form"><label class="oculto" for="bot-in">Pregunta a Vigía</label><input id="bot-in" autocomplete="off" placeholder="${esc(o.placeholder || 'Pregunta o escribe para filtrar…')}"><button class="bot-env" aria-label="Enviar">${ic('enviar', 18)}</button></form>
    </section>
    <button class="bot-btn" aria-label="Abrir el asistente de Vigía" aria-expanded="false"><span class="bot-robot" aria-hidden="true"></span><span class="bot-aviso" hidden>${ABIERTAS.length}</span></button>`;
  document.body.appendChild(raiz);
  const btn = $('.bot-btn', raiz), panel = $('.bot-panel', raiz), msgs = $('.bot-msgs', raiz), inp = $('#bot-in', raiz), sug = $('.bot-sug', raiz);
  const programarGestos = animarBot(btn);
  const pintarSug = () => { sug.innerHTML = sugerencias().map(x => `<button class="chip-b" data-s="${esc(x)}">${esc(x)}</button>`).join(''); $$('[data-s]', sug).forEach(b => b.onclick = () => preguntar(b.dataset.s)); };
  const saludo = () => {
    msgs.innerHTML = `<div class="bm bot-m">Hola. Pregúntame qué mirar primero, por un restaurante, un canal o una zona, o por una alerta. Me acuerdo de lo que hablamos, así que puedes seguir con «¿y en domicilio?». ${o.filtrar ? 'Si escribes algo como «Madrid que caen», sin interrogación, filtro la lista por ti.' : ''}<span class="bm-pie" data-pie-bot>${ic('ok', 11, 3)} Respuestas preparadas en el navegador con los datos de Vigía</span></div>`;
    SRV.listo.then(() => DIA.listo).then(() => { const pie = $('[data-pie-bot]', raiz); if (!pie) return;
      if (DIA.api && SRV.ia) pie.innerHTML = `${ic('chispa', 11)} IA conectada: consulta los datos del ${fecha(idxF(DIA.fecha || DIA.max))} y las cifras las comprueba el motor`;
      else if (DIA.api) pie.innerHTML = `${ic('ok', 11, 3)} Sin IA configurada: respuestas estándar de Vigía con los datos del servidor`;
      else if (SRV.ia) pie.innerHTML = `${ic('chispa', 11)} IA conectada: redacta la IA y las cifras las comprueba el motor`; });
  };
  saludo(); pintarSug();
  const abrir = () => { raiz.classList.add('on'); btn.setAttribute('aria-expanded', 'true'); programarGestos(); panel.setAttribute('aria-hidden', 'false'); $('.bot-aviso', raiz).hidden = true; pintarSug(); setTimeout(() => inp.focus(), 380); };
  const cerrar = () => { raiz.classList.remove('on'); btn.setAttribute('aria-expanded', 'false'); programarGestos(); panel.setAttribute('aria-hidden', 'true'); };
  btn.onclick = () => raiz.classList.contains('on') ? cerrar() : abrir();
  $('.bot-x', raiz).onclick = cerrar;
  $('.bot-nuevo', raiz).onclick = () => { CHAT.hist = []; saludo(); sug.hidden = false; pintarSug(); inp.focus(); };
  let ocupado = false;
  function preguntar(q) {
    abrir(); if (!q || ocupado) return;
    const f = filtroNatural(q);
    msgs.insertAdjacentHTML('beforeend', `<div class="bm yo">${esc(q)}</div>`); sug.hidden = true;
    if (o.filtrar && f.txt && !/[?¿]/.test(q) && o.filtrar(f, q)) {
      msgs.insertAdjacentHTML('beforeend', `<div class="bm bot-m">Hecho: he filtrado la lista por <b>${esc(f.txt)}</b>.</div>`); msgs.scrollTop = 1e6; sonido(); return;
    }
    ocupado = true;
    msgs.insertAdjacentHTML('beforeend', `<div class="bm bot-m" data-pens><span class="puntos-esc"><i></i><i></i><i></i></span><span class="bm-estado" data-pens-tx>Consultando los datos…</span></div>`); msgs.scrollTop = 1e6;
    const lento = setTimeout(() => { const t = $('[data-pens-tx]', msgs); if (t) t.textContent = 'Sigo consultando: algunas preguntas necesitan varias consultas…'; }, 8000);
    const actual = E.sel && POR_ID.get(E.sel), historial = CHAT.hist.slice(-6);
    Promise.all([responderIA(q, actual, { historial }), esperar(MOV ? 450 : 0)]).then(([R]) => {
      clearTimeout(lento); ocupado = false;
      CHAT.hist.push({ rol: 'persona', texto: q }, { rol: 'vigia', texto: R.txt.slice(0, 600) });
      const m = $('[data-pens]', msgs); m.dataset.origen = R.ia ? 'ia' : 'navegador'; m.removeAttribute('data-pens'); m.innerHTML = `<span class="bm-tx"></span>`;
      if (R.estado && ESTADOS[R.estado]) m.insertAdjacentHTML('afterbegin', `<span class="bm-estado ${R.estado}">${ic(R.estado === 'tiempo' ? 'reloj' : 'cerrar', 12, 2.6)} ${ESTADOS[R.estado]}</span>`);
      /* se traduce entera antes de escribirla: por trozos la traducción no la reconoce y se vería en español */
      const el = $('.bm-tx', m), pal = tr(R.txt).split(/(\s+)/); let k = 0;
      const cartas = new Map((R.cards || []).map(c => [c.alerta_id, c]));
      const fin = () => {
        m.insertAdjacentHTML('beforeend', graficoChat(R.grafico)
          + (R.cards.length ? `<span class="bm-cards">${R.cards.map(c => `<button class="bm-card" data-a="${esc(c.alerta_id)}">${anillo(c.sc, 30, 3.5)}<span><b>${esc(c.restaurante)} · ${esc(c.canal)}</b><small>${esc(c.tipo)}${c.fecha ? ' · ' + fecha(idxF(c.fecha)) : ''}</small></span><em class="num" style="color:${colImp(c.impacto_eur)}">${eurK(c.impacto_eur)}</em></button>`).join('')}</span>` : '')
          + (R.copiar ? `<button class="chip-b bm-cop">${ic('copiar', 13)} Copiar</button>` : '') + (R.sug ? `<span class="bm-cards">${sugerencias().map(x => `<button class="chip-b" data-s2="${esc(x)}">${esc(x)}</button>`).join('')}</span>` : '')
          + (R.herr && R.herr.length ? `<span class="bm-herr">${ic('lupa', 11, 2.6)} Ha consultado: ${R.herr.map(h => `<em>${esc(herrTxt(h))}</em>`).join(' ')}</span>` : '')
          + (R.aviso && !R.estado ? `<span class="bm-aviso">${esc(R.aviso)}</span>` : '')
          + `<span class="bm-pie">${ic(R.ia ? 'chispa' : 'ok', 11, 3)} ${pieRespuesta(R)}</span>`);
        $$('[data-a]', m).forEach(b => b.onclick = () => { cerrar(); abrirTarjeta(cartas.get(b.dataset.a), b); });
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
  addEventListener('hashchange', () => { if (raiz.classList.contains('on') && !sug.hidden) pintarSug(); });
  return { abrir, cerrar, preguntar, sugerencias: pintarSug };
}
