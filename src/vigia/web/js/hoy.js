/* Vista «Hoy»: el centro de mando del día simulado. En 10 segundos, qué mirar hoy.
   Con `vigia servir` todo sale de la API para el día elegido (/api/dia y /api/red): al cambiar la fecha cambia la vista
   entera y nada es posterior a ese día. Abierta como fichero, muestra el último día con los datos incrustados. */
/* ---------- piezas circulares */
function gauge(o) {
  const r = 62, g0 = -135, g1 = 135, L = rad(g1 - g0) * r, f = entre(o.f);
  return `<div class="gauge${o.peq ? ' peq' : ''}"><div class="g-c"><svg viewBox="-80 -80 160 160" aria-hidden="true"><path class="pista" d="${arcoD(r, g0, g1)}"/>
      <path class="arco" d="${arcoD(r, g0, g1)}" stroke="${o.col}" stroke-dasharray="${L.toFixed(1)}" stroke-dashoffset="${L.toFixed(1)}" data-off="${(L * (1 - f)).toFixed(1)}"/></svg>
      <b class="num ${o.cls || ''}${String(fmtK(o.n, o.fmt)).length > 5 ? ' largo' : ''}" ${o.contar ? `data-cuenta="${o.n}" data-fmt="${o.fmt || ''}"` : ''}>${fmtK(o.n, o.fmt)}</b></div><span class="g-t"><small>${o.txt}</small><em>${o.sub || ''}</em></span></div>`;
}
const animarGauges = root => requestAnimationFrame(() => setTimeout(() => $$('.gauge .arco', root).forEach(a => a.style.strokeDashoffset = a.dataset.off), 80));

/* ---------- el día simulado: de dónde salen los datos */
const DIA = { fecha: null, min: null, max: null, api: false, sinteticos: false, datos: null, cache: new Map(), pide: 0, mostrar: 12, baraja: new Map() };
const idxF = f => Math.round((Date.parse(f + 'T00:00:00Z') - F0) / 864e5);
const fDeIdx = i => dt(i).toISOString().slice(0, 10);
const masDias = (f, n) => fDeIdx(idxF(f) + n);
const cap = s => s ? s[0].toUpperCase() + s.slice(1) : s;
const pctSin = v => pct(Math.abs(v)).replace(/^[+−]/, '');
/* Los textos de la simulación pueden traer «12.5 %»: en pantalla, «12,5 %» */
const numEs = t => IDI === 'en' ? String(t ?? '') : String(t ?? '').replace(/(\d)\.(\d{1,2})(?!\d)/g, '$1,$2');
const leerJSON = async ruta => { const r = await fetch(ruta, { cache: 'no-store' }); if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); };
DIA.listo = SRV.listo.then(async () => {
  if (!SRV.on) return;
  try { const e = await leerJSON('/api/estado'); Object.assign(DIA, { api: true, min: e.primera_fecha, max: e.ultima_fecha, sinteticos: e.sinteticos }); }
  catch (e) { /* sin histórico de la simulación: se queda en el último día con los datos de la interfaz */ }
});

/* Cada alerta, en una fila común venga de la API (alerta del contrato) o de los datos incrustados (episodio) */
const filaAPI = a => ({ id: a.alerta_id, rid: a.restaurante_id, canal: canalTxt(a.canal), sube: a.tipo === 'subida', que: numEs(a.explicacion_corta),
  eur: a.impacto_eur, pct: a.desviacion_pct, urg: a.urgencia, nivel: a.prioridad, puntos: a.prioridad_puntos, dias: a.dias_seguidos || 1, api: a });
const filaEp = a => ({ id: a.alerta_id, rid: a.restaurante_id, canal: a.canal, sube: a.direccion === 'subida', que: fraseIA(a),
  eur: a.impacto_diario_eur ?? a.impacto_eur, pct: a.desviacion_pct, urg: String(a.urgencia || '').toLowerCase() || null,
  nivel: String(a.prioridad || nivelTxt(scoreDe(a))).toLowerCase(), puntos: scoreDe(a), dias: a.dias || 1, ep: a });

function diaLocal() {
  const alertas = TOP.filter(a => a.td === D.hoy).map(filaEp).sort((x, y) => y.puntos - x.puntos), red = D.red || { puntos: [], locales: [] };
  const ult = red.puntos[red.puntos.length - 1] || {};
  return { fecha: D.hasta, filas: alertas, avisos: [], grupos: D.grupos || [], red,
    resumen: { alertas: alertas.length, alertas_altas: alertas.filter(f => f.nivel === 'alta').length,
      eur_por_debajo: alertas.reduce((s, f) => s + Math.min(0, f.eur), 0), eur_por_encima: alertas.reduce((s, f) => s + Math.max(0, f.eur), 0),
      restaurantes_revisados: ult.restaurantes ?? D.rest.length, restaurantes_con_alerta: new Set(alertas.map(f => f.rid)).size } };
}
async function cargarDia(f) {
  await DIA.listo;
  if (!DIA.api) { DIA.fecha = D.hasta; return diaLocal(); }
  const k = f || DIA.fecha || DIA.max;
  if (!DIA.cache.has(k)) DIA.cache.set(k, Promise.all([leerJSON('/api/dia?fecha=' + k), leerJSON('/api/red?fecha=' + k)])
    .then(([d, red]) => ({ fecha: d.dia_simulado, filas: d.alertas.map(filaAPI), avisos: d.avisos_red, grupos: d.grupos || [], resumen: d.resumen, red })));
  try { const x = await DIA.cache.get(k); DIA.fecha = x.fecha; return x; }
  catch (e) { DIA.cache.delete(k); aviso('No se pudo leer ese día de la simulación.', null, 'cerrar'); throw e; }
}

/* ---------- una alerta de la API, lista para el detalle y el briefing: su serie (/api/serie) y la forma del panel */
function episodioDeAPI(a) {
  const r = REST.get(a.restaurante_id) || {}, sube = a.tipo === 'subida', canal = canalTxt(a.canal), t1 = idxF(a.fecha), dias = a.dias_seguidos || 1;
  const W = E.w, tot = W.wi + W.ws + W.wp || 1, dg = a.desglose_prioridad || {}, comp = (k, w) => w ? Math.min(1, (dg[k] || 0) * tot / (100 * w)) : 0;
  const tk = a.tickets_esperados ? (a.tickets / a.tickets_esperados - 1) * 100 : 0;
  const tm = a.tickets && a.tickets_esperados && a.ventas_esperadas ? ((a.ventas / a.tickets) / (a.ventas_esperadas / a.tickets_esperados) - 1) * 100 : 0;
  const lgTk = Math.abs(Math.log1p(tk / 100) || 0), lgTm = Math.abs(Math.log1p(tm / 100) || 0);
  return { alerta_id: a.alerta_id, restaurante_id: a.restaurante_id, restaurante: r.n || a.restaurante_id, marca: 'Burger King', pais: 'ES',
    provincia: r.prov || SIN_UBI, zona: r.com || SIN_UBI, tipologia: r.tip || '', canal, metrica: a.metrica,
    titulo: `${canal} de ${r.n || a.restaurante_id}: ${sube ? 'sube' : 'cae'} ${pctSin(a.desviacion_pct)} el ${fecha(t1, true)}`,
    tipo_alerta: 'puntual', direccion: sube ? 'subida' : 'caída', estado: 'abierta', dias, t0: t1 - dias + 1, t1, td: t1,
    real_eur: a.ventas, esperado_eur: a.ventas_esperadas, desviacion_pct: a.desviacion_pct, desviacion_actual_pct: a.desviacion_pct,
    impacto_eur: a.impacto_eur, impacto_diario_eur: a.impacto_eur, impacto_proyectado_4s_eur: null,
    palanca: lgTk >= 2 * lgTm ? 'tickets' : lgTm >= 2 * lgTk ? 'ticket_medio' : 'ambos', tickets_pct: tk, ticket_medio_pct: tm,
    comparables_pct: null, calendario: '', canales_afectados: (a.canales_afectados || []).map(canalTxt).join(', '),
    confianza: cap(a.confianza), confianza_motivo: ((a.motivos || []).find(m => m.regla === 'variabilidad') || {}).texto || '',
    motivos: a.motivos || [], explicacion: numEs(a.explicacion), explicacion_breve: numEs(a.explicacion_corta), recomendacion: a.recomendacion,
    score: a.prioridad_puntos, prioridad: cap(a.prioridad), urgencia: cap(a.urgencia),
    comp_impacto: comp('impacto', W.wi), comp_rareza: comp('rareza', W.ws), comp_urgencia: comp('urgencia', W.wp),
    racha_dias: dias, severidad: 0, persistencia: dias, alertas_previas_12m: 0, n_restaurantes: 1, agrupada_en: '' };
}
async function prepararAPI(a) {
  if (POR_ID.has(a.alerta_id) && D.win[a.alerta_id]) return POR_ID.get(a.alerta_id);
  const desde = [DIA.min, D.f0, masDias(a.fecha, -104)].filter(Boolean).sort().pop();
  const s = await leerJSON(`/api/serie?fecha=${DIA.fecha}&restaurante=${a.restaurante_id}&canal=${a.canal}&desde=${desde}`);
  const p = s.puntos, r = p.map(x => x.ventas == null ? null : Math.round(x.ventas)), e = p.map(x => x.ventas_esperadas == null ? null : Math.round(x.ventas_esperadas));
  const obj = episodioDeAPI(a), i0 = idxF(p[0].fecha), pre = r.map((v, i) => v != null && e[i] != null && i0 + i < obj.t0 ? v - e[i] : null).filter(v => v != null);
  const med = pre.reduce((x, y) => x + y, 0) / Math.max(1, pre.length);
  D.win[a.alerta_id] = { i0, r, e, sd: pre.length >= 6 ? Math.round(Math.sqrt(pre.reduce((x, y) => x + (y - med) ** 2, 0) / pre.length)) : 0 };
  SERIES.delete(a.alerta_id); POR_ID.set(a.alerta_id, obj);
  return obj;
}
async function abrirFila(f, origen) {
  if (f.ep) return abrirAlerta(f.id, origen);
  try { await prepararAPI(f.api); abrirAlerta(f.id, origen); } catch (e) { aviso('No se pudo abrir el detalle de esta alerta.', null, 'cerrar'); }
}

/* ---------- Hoy: cabecera del día, cifras, aviso de día compartido, lista de prioridad, la red y el briefing */
let BARAJA = ABIERTAS, LOC = new Map();
const LIM_LISTA = 12;
function vInicio(m) {
  const yaMontada = !!$('#hoy-c', m);
  m.innerHTML = `<header class="saludo-e" id="hoy-c"><div class="dia-cab">
      <span class="eti"><span class="sello">${ic('reloj', 12)} Simulación</span><span data-hoy-orig></span></span>
      <div class="dia-nav"><button type="button" class="ib" data-dia="-1" aria-label="Día anterior">${ic('izq', 18, 2.4)}</button>
        <span class="dia-f"><button type="button" class="fecha-dia" id="hoy-f" aria-haspopup="dialog" aria-expanded="false" title="Elegir otro día"></button><div class="cal" id="hoy-cal" role="dialog" aria-label="Elegir el día simulado" hidden></div></span>
        <button type="button" class="ib" data-dia="1" aria-label="Día siguiente">${ic('dcha', 18, 2.4)}</button></div>
      <h1 class="saludo"><span class="realce" data-hoy-titulo>Preparando el día…</span></h1></div>
      <div class="acc"><button class="btn pri" id="b-brief">${ic('chispa', 15)} Empezar el briefing</button><a class="btn" href="#red">Abrir la red ${ic('dcha', 14, 2.2)}</a></div></header>
    <div class="fila-heroe">
      <section class="ventana v-mapa" aria-label="Mapa de la red el día simulado"><div class="mapa-lienzo" id="mapa-i"></div>
        <div class="ley-flota abajo"><span class="esc"><small>cae</small><i style="background:${LEYENDA_ESC}"></i><small>sube</small></span><span>color = últimos 7 días</span><span><i class="pul"></i>número = locales con alerta ese día</span></div>
        <p class="pista-m">Pulsa una provincia para ver sus locales.</p><span class="asa" aria-hidden="true"></span></section>
      <section class="ventana v-cifras" aria-label="El día en cifras"><h2 class="h2">El día en cifras</h2><div class="gauges cinco" id="hoy-cifras"></div></section>
    </div>
    <div id="hoy-avisos"></div>
    <div id="hoy-grupos"></div>
    <section class="ventana v-lista" aria-label="Qué mirar hoy"><div class="cab-v"><h2 class="h2">Qué mirar hoy</h2><span class="sub" id="hoy-lista-s"></span></div><div class="pl" id="hoy-lista"></div></section>
    <div class="fila-red">
      <section class="ventana v-evol" aria-label="La red día a día"><div class="cab-v"><h2 class="h2">La red día a día</h2><span class="sub" id="hoy-evol-s">toda la red frente a lo habitual y alertas de cada día</span></div><div id="hoy-evol" class="evol"></div></section>
      <section class="ventana" id="t-mini"></section>
    </div>
    <section class="ventana v-brief" id="guia" aria-label="Briefing del día"></section>`;
  LOC = new Map();
  MAPA = mapaRed($('#mapa-i', m), {
    alLocal: consulta, valorLoc: r => (LOC.get(r.id) || {}).d ?? null, valorReg: g => media(g.locales.map(r => (LOC.get(r.id) || {}).d ?? null)),
    abLoc: r => ((LOC.get(r.id) || {}).n || 0) > 0,
    alertaDe: (r, el) => { const f = (DIA.datos?.filas || []).find(x => x.rid === r.id); f ? abrirFila(f, el) : consulta(r); }
  });
  pintarTareasMini();
  $('#b-brief', m).onclick = () => $('#guia').scrollIntoView({ behavior: MOV ? 'smooth' : 'auto', block: 'start' });
  $$('[data-dia]', m).forEach(b => b.onclick = () => irDia(masDias(DIA.fecha, +b.dataset.dia)));
  $('#hoy-f', m).onclick = ev => { ev.stopPropagation(); if (!DIA.api) return; calendario($('#hoy-cal', m), $('#hoy-f', m), { dia: idxF(DIA.fecha), min: idxF(DIA.min), max: idxF(DIA.max), alElegir: i => irDia(fDeIdx(i)) }); };
  if (DIA.datos) pintarDia(DIA.datos, !yaMontada);
  else irDia(DIA.fecha, true);
}
async function irDia(f, anim = false) {
  const n = ++DIA.pide, m = $('#vista');
  if (DIA.api && f && (f < DIA.min || f > DIA.max)) return;
  m && $('#hoy-c', m)?.classList.add('cargando');
  let x; try { x = await cargarDia(f); } catch (e) { $('#hoy-c', m)?.classList.remove('cargando'); return; }
  if (n !== DIA.pide || K.vista !== 'inicio' || !$('#hoy-c')) return;
  $('#hoy-c').classList.remove('cargando');
  if (DIA.datos && DIA.datos.fecha !== x.fecha) DIA.mostrar = LIM_LISTA;
  DIA.datos = x; pintarDia(x, anim);
}
function pintarDia(x, anim) {
  const m = $('#vista'), r = x.resumen, i = idxF(x.fecha), d = dt(i), n = x.filas.length;
  /* cabecera */
  $('#hoy-f', m).textContent = `${cap(DSEM[d.getUTCDay()])} ${fecha(i, true)} ${FECHAS_I18N[IDI].de}${d.getUTCFullYear()}`;
  $('[data-hoy-orig]', m).textContent = DIA.api ? ` · ${r.restaurantes_revisados} restaurantes revisados${DIA.sinteticos ? ' · datos de ejemplo' : ''}`
    : ' · último día con datos · para moverte de día, abre Vigía con vigia servir';
  $('[data-hoy-titulo]', m).textContent = n ? `${r.alertas_altas ? `${r.alertas_altas} de prioridad alta y ` : ''}${n} ${n === 1 ? 'alerta' : 'alertas'} que mirar.` : 'Ningún restaurante se sale de lo habitual.';
  $$('[data-dia]', m).forEach(b => { b.hidden = !DIA.api; b.disabled = !DIA.api || (+b.dataset.dia < 0 ? x.fecha <= DIA.min : x.fecha >= DIA.max); });
  $('#hoy-f', m).disabled = !DIA.api;
  /* cifras */
  const c = $('#hoy-cifras', m), tot = Math.abs(r.eur_por_debajo) + r.eur_por_encima || 1;
  c.classList.toggle('quieto', !anim);
  c.innerHTML = gauge({ n: r.alertas_altas, contar: anim, txt: 'alertas de prioridad alta', sub: `de ${r.alertas} ${r.alertas === 1 ? 'alerta' : 'alertas'} del día`, f: r.alertas_altas / Math.max(1, r.alertas), col: 'url(#gradAnillo)' })
    + gauge({ n: r.eur_por_debajo, fmt: 'eurk', contar: anim, cls: 'baja-tx', txt: 'por debajo de lo habitual', sub: 'suma de las caídas · euros escalados', f: Math.abs(r.eur_por_debajo) / tot, col: 'url(#gBajaH)' })
    + gauge({ n: r.eur_por_encima, fmt: 'eurk', contar: anim, cls: 'sube-tx', txt: 'por encima de lo habitual', sub: 'suma de las subidas', f: r.eur_por_encima / tot, col: 'url(#gOk)' })
    + gauge({ n: r.restaurantes_revisados, contar: anim, txt: 'restaurantes revisados', sub: `${r.restaurantes_con_alerta} con alguna alerta`, f: r.restaurantes_con_alerta / Math.max(1, r.restaurantes_revisados), col: 'url(#gEsc)' })
    + gauge({ n: x.avisos.length, contar: anim, txt: x.avisos.length === 1 ? 'día compartido' : 'días compartidos', sub: x.avisos.length ? 'avisos de red, aparte' : 'ningún evento general', f: x.avisos.length ? 1 : 0, col: 'url(#gEsc)' });
  if (anim) contar(c);
  animarGauges(c);
  /* aviso de evento compartido: no son alertas de un local */
  $('#hoy-avisos', m).innerHTML = x.avisos.length ? `<section class="ventana v-aviso" role="note" aria-label="Días compartidos"><span class="av-gr">${ic('pulso', 22, 2.2)}</span>
      <div><h2 class="h2">Día compartido en la red</h2><p class="sub">Muchos restaurantes se mueven a la vez: es un evento general y no se cuenta como alerta de cada local.</p>
      <ul>${x.avisos.map(a => `<li><b>${esc(a.ambito)}${a.canal ? ' · ' + esc(canalTxt(a.canal)) : ''}</b><span>${esc(numEs(a.texto))}</span><em class="num ${a.tipo === 'caida' ? 'baja-tx' : 'sube-tx'}">${a.restaurantes} locales</em></li>`).join('')}</ul></div></section>` : '';
  pintarGrupos(x);
  pintarLista(x);
  /* la red */
  LOC = new Map(x.red.locales.map(l => [l.restaurante_id, { d: l.desviacion_pct, n: l.alertas }]));
  MAPA && MAPA.pintar(false);
  const ult = x.red.puntos[x.red.puntos.length - 1];
  $('#hoy-evol-s', m).textContent = ult ? `${x.red.puntos.length} días hasta el ${fecha(i)} · ese día, la red ${pct(ult.desviacion_pct)} frente a lo habitual` : '';
  requestAnimationFrame(() => evolucionRed($('#hoy-evol', m), x.red.puntos, anim));
  /* briefing: las alertas del día, de más a menos prioridad */
  prepararBaraja(x);
}
function pintarLista(x) {
  const h = $('#hoy-lista'), n = x.filas.length, ver = x.filas.slice(0, DIA.mostrar);
  $('#hoy-lista-s').textContent = n ? `${n} ${n === 1 ? 'alerta' : 'alertas'} de más a menos prioridad · pulsa una para ver el detalle` : '';
  if (!n) { h.innerHTML = `<p class="vacio">Ningún restaurante se sale de lo habitual este día. ${x.avisos.length ? 'Lo que se mueve es un día compartido, arriba.' : ''}</p>`; return; }
  h.innerHTML = `<div class="pl-cab" aria-hidden="true"><span>Prioridad</span><span>Restaurante</span><span>Qué pasa</span><span>Euros</span><span>%</span><span>Urgencia</span></div>
    <ul>${ver.map(f => { const R = REST.get(f.rid);
      return `<li><button type="button" class="pl-f${f.sube ? ' sube' : ''}" data-fila="${esc(f.id)}" data-id="${esc(f.id)}">
        <span class="pl-p">${anillo(Math.round(f.puntos), 44, 4)}</span>
        <span class="pl-r"><b>${esc(R ? R.n : f.rid)}</b><small>${esc(f.canal)}${f.dias > 1 ? ` · ${f.dias} días seguidos` : ''}</small></span>
        <span class="pl-q">${esc(f.que)}</span>
        <b class="num pl-eur ${f.eur < 0 ? 'baja-tx' : 'sube-tx'}">${eur(f.eur, true)}</b>
        <span class="num pl-pct">${pct(f.pct)}</span>
        <span class="pl-u u-${f.urg || 'baja'}">${f.urg ? 'Urgencia ' + f.urg : '—'}</span></button></li>`; }).join('')}</ul>
    ${n > ver.length ? `<button type="button" class="btn pl-mas" data-mas>Ver las ${n} alertas del día</button>` : n > LIM_LISTA ? '<button type="button" class="btn pl-mas" data-menos>Ver solo las primeras</button>' : ''}`;
  $$('[data-fila]', h).forEach(b => b.onclick = () => abrirFila(x.filas.find(f => f.id === b.dataset.fila), b));
  const mas = $('[data-mas]', h), menos = $('[data-menos]', h);
  if (mas) mas.onclick = () => { DIA.mostrar = n; pintarLista(x); };
  if (menos) menos.onclick = () => { DIA.mostrar = LIM_LISTA; pintarLista(x); h.scrollIntoView({ block: 'nearest' }); };
}
/* La red día a día: barras de la desviación de toda la red (color de cae/sube) y, debajo, las alertas de cada día */
function evolucionRed(host, puntos, anim) {
  if (!host || !puntos.length) { if (host) host.innerHTML = ''; return; }
  const W = Math.max(260, host.clientWidth), IZ = 40, H1 = 150, H2 = 46, gap = 18, N = puntos.length, bw = (W - IZ) / N;
  const lim = Math.max(4, ...puntos.map(p => Math.abs(p.desviacion_pct ?? 0))), y0 = H1 / 2, Y = v => y0 - v / lim * (H1 / 2 - 6);
  const maxA = Math.max(1, ...puntos.map(p => p.alertas)), A = v => v / maxA * (H2 - 4);
  let b = '', a = '', meses = '';
  puntos.forEach((p, i) => {
    const x = IZ + i * bw, v = p.desviacion_pct;
    if (v != null) { const y = Y(v); b += `<rect x="${(x + .6).toFixed(1)}" y="${Math.min(y, y0).toFixed(1)}" width="${Math.max(1, bw - 1.2).toFixed(1)}" height="${Math.max(1, Math.abs(y - y0)).toFixed(1)}" rx="1.5" style="fill:${tono(v)}"/>`; }
    const hc = A(p.caidas), hs = A(p.subidas), base = H1 + gap + H2;
    if (hc) a += `<rect class="ev-c" x="${(x + .6).toFixed(1)}" y="${(base - hc).toFixed(1)}" width="${Math.max(1, bw - 1.2).toFixed(1)}" height="${hc.toFixed(1)}"/>`;
    if (hs) a += `<rect class="ev-s" x="${(x + .6).toFixed(1)}" y="${(base - hc - hs).toFixed(1)}" width="${Math.max(1, bw - 1.2).toFixed(1)}" height="${hs.toFixed(1)}"/>`;
    const d = idxF(p.fecha); if (dt(d).getUTCDate() === 1) meses += `<text class="ev-m" x="${(x + 2).toFixed(1)}" y="${H1 + gap + H2 + 16}">${mes(d)}</text>`;
  });
  const xHoy = IZ + (N - 1) * bw, lbl = v => pct(v, 0);
  host.innerHTML = `<svg class="ev-svg${anim ? ' entra' : ''}" viewBox="0 0 ${W} ${H1 + gap + H2 + 22}" width="${W}" height="${H1 + gap + H2 + 22}" role="img" aria-label="Desviación diaria de la red y alertas por día">
    <line class="ev-0" x1="${IZ}" x2="${W}" y1="${y0}" y2="${y0}"/><text class="ev-y" x="0" y="11">${lbl(lim)}</text><text class="ev-y" x="0" y="${H1 - 2}">${lbl(-lim)}</text>
    <g class="ev-b">${b}</g><text class="ev-t" x="0" y="${H1 + gap + 8}">Alertas</text><g class="ev-a">${a}</g>${meses}
    <rect class="ev-hoy" x="${(xHoy - 1).toFixed(1)}" y="0" width="${(bw + 2).toFixed(1)}" height="${H1 + gap + H2}" rx="3"/><rect class="ev-sel" y="0" width="${bw.toFixed(1)}" height="${H1 + gap + H2}" rx="2" hidden/></svg>`;
  const svg = $('svg', host), sel = $('.ev-sel', svg);
  host.onpointermove = ev => {
    const bx = svg.getBoundingClientRect(), i = Math.max(0, Math.min(N - 1, Math.floor(((ev.clientX - bx.left) / bx.width * W - IZ) / bw))), p = puntos[i];
    sel.hidden = false; sel.setAttribute('x', (IZ + i * bw).toFixed(1));
    tip.ver(`<b>${cap(DSEM[dt(idxF(p.fecha)).getUTCDay()])} ${fecha(idxF(p.fecha))}</b><br>Red ${pct(p.desviacion_pct)} frente a lo habitual<br>${p.alertas} ${p.alertas === 1 ? 'alerta' : 'alertas'} · ${p.caidas} caídas, ${p.subidas} subidas${DIA.api && i < N - 1 ? '<br><small>Pulsa para ir a ese día</small>' : ''}`, ev.clientX, ev.clientY);
  };
  host.onpointerleave = () => { sel.hidden = true; tip.fuera(); };
  host.onclick = ev => { if (!DIA.api) return; const bx = svg.getBoundingClientRect(), i = Math.floor(((ev.clientX - bx.left) / bx.width * W - IZ) / bw); if (i >= 0 && i < N - 1) { tip.fuera(); irDia(puntos[i].fecha); } };
}
function pintarTareasMini() {
  const h = $('#t-mini'); if (!h) return; const { n, h: hh } = progresoTareas();
  h.innerHTML = `<div class="cab-v"><h2 class="h2">Tu bandeja de tareas</h2><a class="enl" href="#tareas">Abrir ${ic('dcha', 13, 2.4)}</a></div>
    <div class="t-mini">${anillosTareas(180)}<div>${n ? leyTareas() + `<p class="sub">${hh === n ? '¡Todo hecho! Buen trabajo.' : `${n - hh} por hacer.`}</p>` : '<p class="sub">Aún no hay tareas. Acepta el plan de la IA en el briefing o en el detalle y sus pasos aparecerán aquí.</p>'}</div></div>`;
  animarAnillos(h);
}

/* ---------- briefing: una baraja con las alertas del día. La carta vista pasa al final del mazo; la siguiente avanza. */
const BARAJA_N = 8;
async function prepararBaraja(x) {
  const n = DIA.pide, filas = x.filas.slice(0, BARAJA_N);
  if (!DIA.api) { BARAJA = filas.map(f => f.ep).filter(Boolean); K.paso = 0; return pintarGuia(); }
  if (!DIA.baraja.has(x.fecha)) { BARAJA = null; pintarGuia(); }
  const lista = DIA.baraja.get(x.fecha) || (await Promise.all(filas.map(f => prepararAPI(f.api).catch(() => null)))).filter(Boolean);
  DIA.baraja.set(x.fecha, lista);
  if (n !== DIA.pide || K.vista !== 'inicio') return;
  BARAJA = lista; K.paso = 0; pintarGuia();
}
const GUIA_N = () => (BARAJA || []).length + 1;               /* las alertas del día y una carta de resumen */
function cartaHTML(k) {
  const L = BARAJA, n = L.length;
  if (k < n) {
    const a = L[k], hecho = E.hechas.has(a.alerta_id), sc = scoreDe(a);
    return `<article class="carta-b" data-k="${k}"><span class="ojeada">${k + 1} de ${n} · ${esc(a.titulo)}</span>
      <div class="c-txt"><span class="num-paso">${k + 1} de ${n} · prioridad ${nivelTxt(sc)} · ${sc}</span><h3>${esc(a.titulo)}</h3><p>${esc(fraseIA(a))}</p>
        <div class="acc">${hecho ? `<span class="chip ok">${ic('ok', 12, 3)} Plan aceptado</span>` : `<button type="button" class="btn pri" data-plan="${a.alerta_id}">${ic('chispa', 15)} Aceptar el plan</button>`}<button type="button" class="btn" data-ver="${a.alerta_id}">Ver todo el detalle</button></div></div>
      <div class="c-graf" data-g="${a.alerta_id}"></div></article>`;
  }
  const { n: tn, h } = progresoTareas(), pc = Math.round(L.filter(a => E.hechas.has(a.alerta_id)).length / Math.max(1, n) * 100);
  const ult = DIA.datos && DIA.datos.red.puntos[DIA.datos.red.puntos.length - 1], total = DIA.datos ? DIA.datos.filas.length : n;
  return `<article class="carta-b fin" data-k="${k}"><span class="ojeada">Resumen del briefing</span>
    <div class="c-txt"><span class="num-paso">Resumen</span><h3>${n ? `Has repasado las ${n} alertas más prioritarias${total > n ? ` de ${total}` : ''}.` : 'Hoy no hay alertas que repasar.'}</h3><p>${tn ? `Tienes ${tn - h} tareas pendientes en la bandeja.` : 'Si aceptas el plan de alguna, sus pasos irán a la bandeja de tareas.'}${ult ? ` Ese día, toda la red vendió ${pct(ult.desviacion_pct)} frente a lo habitual.` : ''} La baraja vuelve a empezar.</p>
      <div class="acc"><a class="btn pri" href="#tareas">Ir a tareas</a>${n ? '<button type="button" class="btn" data-ir="0">Volver a la primera</button>' : ''}</div></div>
    <div class="c-graf fin-g">${anillo(pc, 170, 14, 'url(#gradAnillo)').replace(/<b>(\d+)<\/b>/, '<b>$1%</b>')}<small>planes aceptados</small></div></article>`;
}
function pintarGuia() {
  const g = $('#guia'); if (!g) return;
  const cab = n => `<div class="guia-cab"><span class="spot-ia">${ic('chispa', 16)}</span><div><h2 class="h2">Briefing del día</h2><span class="sub">Preparado por la IA · ${n} ${n === 1 ? 'alerta' : 'alertas'} del día simulado, de más a menos prioritaria. Pasa la carta y va al final del mazo.</span></div>`;
  if (!BARAJA) { g.innerHTML = cab(DIA.datos ? Math.min(BARAJA_N, DIA.datos.filas.length) : 0) + `</div><p class="sub guia-carga"><span class="puntos-esc"><i></i><i></i><i></i></span> Preparando las cartas del día…</p>`; return; }
  const N = GUIA_N(); K.paso = ((K.paso % N) + N) % N;
  g.innerHTML = cab(BARAJA.length) + `<div class="nav-b"><button type="button" class="ib" data-mov="-1" aria-label="Carta anterior">${ic('izq', 16, 2.4)}</button><div class="pasos-d">${Array.from({ length: N }, (_, k) => `<button type="button" data-ir="${k}" aria-label="${k < N - 1 ? 'Alerta ' + (k + 1) : 'Resumen'}"></button>`).join('')}</div><button type="button" class="ib" data-mov="1" aria-label="Siguiente carta">${ic('dcha', 16, 2.4)}</button></div></div>
    <div class="baraja" tabindex="-1">${Array.from({ length: N }, (_, k) => cartaHTML(k)).join('')}</div><span class="asa" aria-hidden="true"></span>`;
  ordenarBaraja(false);
  $$('.carta-b [data-g]', g).forEach(h => requestAnimationFrame(() => area(h, POR_ID.get(h.dataset.g), { modo: 'semanal', H: 230, clave: 'guia', sinFest: true })));
  $$('[data-ver]', g).forEach(b => b.onclick = () => abrirAlerta(b.dataset.ver, b.closest('.carta-b')));
  $$('[data-plan]', g).forEach(b => b.onclick = () => { aceptarPlan(POR_ID.get(b.dataset.plan)); setTimeout(() => moverBaraja(1), MOV ? 520 : 0); });
  $$('[data-ir]', g).forEach(b => b.onclick = () => irBaraja(+b.dataset.ir));
  $$('[data-mov]', g).forEach(b => b.onclick = () => moverBaraja(+b.dataset.mov));
  const baraja = $('.baraja', g);
  baraja.onkeydown = ev => { if (ev.key === 'ArrowRight') { ev.preventDefault(); moverBaraja(1); } if (ev.key === 'ArrowLeft') { ev.preventDefault(); moverBaraja(-1); } };
  /* arrastrar la carta de delante: sigue al dedo; suelta lejos y pasa */
  let x0 = null, dx = 0, c = null;
  baraja.onpointerdown = ev => { c = ev.target.closest('.carta-b.frente'); if (!c || ev.target.closest('button,a,.graf') || $('.carta-b.va, .carta-b.viene', baraja)) { c = null; return; } x0 = ev.clientX; dx = 0; c.classList.add('arrastra'); baraja.setPointerCapture(ev.pointerId); };
  baraja.onpointermove = ev => { if (x0 == null) return; dx = ev.clientX - x0; c.style.translate = `${dx}px 0`; c.style.rotate = `${dx / 40}deg`; };
  baraja.onpointerup = baraja.onpointercancel = () => { if (x0 == null) return; c.classList.remove('arrastra'); c.style.translate = ''; c.style.rotate = ''; x0 = null; if (Math.abs(dx) > 90) moverBaraja(dx < 0 ? 1 : -1); };
}
/* profundidad de cada carta: 0 delante, 1 y 2 asoman por arriba, el resto espera detrás */
function ordenarBaraja() {
  const g = $('#guia'); if (!g) return; const N = GUIA_N();
  $$('.carta-b', g).forEach(c => { const d = (+c.dataset.k - K.paso + N) % N; c.dataset.d = Math.min(d, 3); c.classList.toggle('frente', d === 0); c.inert = d !== 0; d ? c.setAttribute('aria-hidden', 'true') : c.removeAttribute('aria-hidden'); });
  $$('.pasos-d button', g).forEach((b, k) => { b.classList.toggle('on', k === K.paso); k === K.paso ? b.setAttribute('aria-current', 'step') : b.removeAttribute('aria-current'); });
}
function moverBaraja(paso) {
  const g = $('#guia'); if (!g || $('.carta-b.va, .carta-b.viene', g)) return; const N = GUIA_N();
  const sale = $('.carta-b.frente', g);
  K.paso = (K.paso + paso + N) % N;
  const entra = $(`.carta-b[data-k="${K.paso}"]`, g);
  if (MOV && sale && entra) {
    /* adelante: la carta de delante sale por un lado y se mete al final. Atrás: la del final vuelve por el mismo camino */
    const anim = paso > 0 ? sale : entra, va = paso > 0; anim.classList.add(va ? 'va' : 'viene');
    /* el orden de capas cambia a mitad del gesto, cuando la carta está fuera del mazo */
    if (va) { anim.classList.add('arriba'); setTimeout(() => anim.classList.remove('arriba'), 330); } else setTimeout(() => anim.classList.add('arriba'), 370);
    anim.addEventListener('animationend', () => anim.classList.remove('va', 'viene', 'arriba'), { once: true });
  }
  ordenarBaraja();
}
function irBaraja(k) { const N = GUIA_N(); if (k === K.paso) return; const adelante = (k - K.paso + N) % N; if (adelante === 1) return moverBaraja(1); if (adelante === N - 1) return moverBaraja(-1); K.paso = k; ordenarBaraja(); }
