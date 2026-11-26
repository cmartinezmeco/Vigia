/* Vista «Hoy»: el centro de mando del día simulado. En 10 segundos, qué mirar hoy.
   Con `vigia servir` todo sale de la API para el día elegido (/api/dia y /api/red): al cambiar la fecha cambia la vista
   entera. Las alertas son las de la entrega (`vigia detectar`): análisis retrospectivo. Abierta como fichero, muestra
   el último día con los datos incrustados. */
/* ---------- piezas circulares */
/* Con `marca` (0 a 1) el arco es una escala completa (de ext[0] a ext[1]) y un punto marca el valor: lo usa La red */
function gauge(o) {
  const r = 62, g0 = -135, g1 = 135, L = rad(g1 - g0) * r, f = entre(o.f), escala = o.marca != null;
  let extra = '';
  if (escala) {
    const [x, y] = pol(r, g0 + (g1 - g0) * entre(o.marca)), [ax, ay] = pol(r + 2, g0), [bx, by] = pol(r + 2, g1);
    extra = `<circle class="marca" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="9"/><text class="ext" x="${(ax + 4).toFixed(0)}" y="${(ay + 24).toFixed(0)}">${o.ext[0]}</text><text class="ext" x="${(bx - 4).toFixed(0)}" y="${(by + 24).toFixed(0)}">${o.ext[1]}</text>`;
  }
  return `<div class="gauge${o.peq ? ' peq' : ''}"><div class="g-c"><svg viewBox="-80 -80 160 160" aria-hidden="true"><path class="pista" d="${arcoD(r, g0, g1)}"/>
      <path class="arco" d="${arcoD(r, g0, g1)}" stroke="${o.col}" stroke-dasharray="${L.toFixed(1)}" stroke-dashoffset="${escala ? 0 : L.toFixed(1)}" data-off="${escala ? 0 : (L * (1 - f)).toFixed(1)}"/>${extra}</svg>
      <b class="num ${o.cls || ''}${String(fmtK(o.n, o.fmt)).length > 5 ? ' largo' : ''}" ${o.contar ? `data-cuenta="${o.n}" data-fmt="${o.fmt || ''}"` : ''}>${fmtK(o.n, o.fmt)}</b></div><span class="g-t"><small>${o.txt}</small><em>${o.sub || ''}</em></span></div>`;
}
const animarGauges = root => requestAnimationFrame(() => setTimeout(() => $$('.gauge .arco', root).forEach(a => a.style.strokeDashoffset = a.dataset.off), 80));

/* ---------- el día simulado: de dónde salen los datos */
const DIA = { fecha: null, min: null, max: null, api: false, sinteticos: false, sinHistorico: false, datos: null, cache: new Map(), pide: 0, mostrar: 10, baraja: new Map() };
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
  try {
    const e = await leerJSON('/api/estado');
    /* Sin Parquet, la API ofrece ejemplos del contrato: no pertenecen a la red real cargada. */
    if (e.sinteticos && !D.sinteticos) { DIA.sinHistorico = true; return; }
    Object.assign(DIA, { api: true, min: e.primera_fecha, max: e.ultima_fecha, sinteticos: e.sinteticos });
  }
  catch (e) { DIA.sinHistorico = true; /* conserva el último día calculado si no se puede leer el histórico */ }
});

/* Cada alerta, en una fila común venga de la API (alerta del contrato) o de los datos incrustados (episodio) */
const periodoImpactoFila = f => f.api || f.ep?.impacto_diario_eur != null || f.dias === 1 ? 'Del día' : 'Acumulado';
const filaAPI = a => ({ id: a.alerta_id, rid: a.restaurante_id, canal: canalTxt(a.canal), sube: a.tipo === 'subida', que: numEs(a.explicacion_corta),
  eur: a.impacto_eur, pct: a.desviacion_pct, metrica: a.metrica, urg: a.urgencia, nivel: a.prioridad, puntos: a.prioridad_puntos, dias: a.dias_seguidos || 1, api: a });
const filaEp = a => ({ id: a.alerta_id, rid: a.restaurante_id, canal: a.canal, sube: a.direccion === 'subida', que: fraseIA(a),
  eur: a.impacto_diario_eur ?? a.impacto_eur, pct: a.desviacion_pct, metrica: a.metrica, urg: String(a.urgencia || '').toLowerCase() || null,
  nivel: nivelAlerta(a, scoreDe(a)), puntos: scoreDe(a), dias: a.dias || 1, ep: a });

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
  catch (e) { DIA.cache.delete(k); aviso('No se pudo leer ese día.', null, 'cerrar'); throw e; }
}

const abrirFila = (f, origen) => f.ep ? abrirAlerta(f.id, origen) : abrirAlertaAPI(f.api, origen);

/* ---------- Hoy: cabecera del día, cifras, aviso de día compartido, lista de prioridad, la red y el briefing */
let BARAJA = ABIERTAS, LOC = new Map();
const LIM_LISTA = 10;
function vInicio(m) {
  const yaMontada = !!$('#hoy-c', m);
  m.innerHTML = `<header class="saludo-e" id="hoy-c"><div class="dia-cab">
      <span class="eti"><span class="sello">${ic('reloj', 12)} Retrospectivo</span><span data-hoy-orig></span></span>
      <div class="dia-nav"><span class="dia-f"><span class="fecha-dia" id="hoy-f"></span></span></div>
      <h1 class="saludo"><span class="realce">Qué mirar ahora</span></h1>
      <nav class="hoy-atajos" aria-label="Resumen de alertas" data-hoy-atajos></nav></div>
      <div class="acc"><button class="btn pri" id="b-brief">${ic('chispa', 15)} Empezar el briefing</button><a class="btn" href="#red">Abrir la red ${ic('dcha', 14, 2.2)}</a></div></header>
    <div class="fila-heroe">
      <section class="ventana v-mapa" aria-label="Mapa de la red el día simulado"><div class="mapa-lienzo" id="mapa-i"></div>
        <div class="ley-flota abajo"><span class="esc"><small>cae</small><i style="background:${LEYENDA_ESC}"></i><small>sube</small></span><span>color = últimos 7 días</span><span><i class="pul"></i>número = locales con alerta ese día</span></div>
        <p class="pista-m">Pulsa una provincia para ver sus locales.</p><span class="asa" aria-hidden="true"></span></section>
      <section class="ventana v-cifras" aria-label="El día en cifras"><h2 class="h2">El día en cifras</h2><div class="gauges cinco" id="hoy-cifras"></div></section>
    </div>
    <section class="ventana v-ahora" id="hoy-ahora" tabindex="-1" aria-label="Lo que se está moviendo ahora"></section>
    <section class="ventana v-brief" id="guia" aria-label="Briefing del día"></section>
    <div id="hoy-avisos"></div>
    <div id="hoy-grupos"></div>
    <section class="ventana v-lista" id="hoy-atipicos" tabindex="-1" aria-label="Alertas de hoy"><div class="cab-v"><h2 class="h2">Alertas de hoy</h2><span class="sub" id="hoy-lista-s"></span></div><div class="pl" id="hoy-lista"></div></section>
    <div class="fila-red">
      <section class="ventana v-evol" aria-label="La red día a día"><div class="cab-v"><h2 class="h2">La red día a día</h2><span class="sub" id="hoy-evol-s">toda la red frente a lo habitual y alertas de cada día</span></div><div id="hoy-evol" class="evol"></div></section>
      <section class="ventana" id="t-mini"></section>
    </div>
`;
  LOC = new Map();
  MAPA = mapaRed($('#mapa-i', m), {
    alLocal: consulta, valorLoc: r => (LOC.get(r.id) || {}).d ?? null, valorReg: g => media(g.locales.map(r => (LOC.get(r.id) || {}).d ?? null)),
    abLoc: r => ((LOC.get(r.id) || {}).n || 0) > 0,
    alertaDe: (r, el) => { const f = (DIA.datos?.filas || []).find(x => x.rid === r.id); f ? abrirFila(f, el) : consulta(r); }
  });
  pintarTareasMini();
  $('#b-brief', m).onclick = () => $('#guia').scrollIntoView({ behavior: MOV ? 'smooth' : 'auto', block: 'start' });
  /* sin navegar por días: la portada es siempre el último día con datos */
  pintarAhora();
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
  $('#hoy-f', m).textContent = `Datos hasta el ${DSEM[d.getUTCDay()]} ${fecha(i, true)} ${FECHAS_I18N[IDI].de}${d.getUTCFullYear()}`;
  /* sin el histórico del servidor, la app usa lo que lleva dentro: se avisa de cómo actualizarlo */
  $('[data-hoy-orig]', m).textContent = ` · ${r.restaurantes_revisados} restaurantes revisados${DIA.sinteticos ? ' · datos de ejemplo' : ''}`
    + (DIA.sinHistorico ? ' · para datos nuevos, ejecuta vigia detectar y reinicia vigia servir' : '');
  const act = tiposActivos(), atajos = $('[data-hoy-atajos]', m);
  atajos.innerHTML = `<button type="button" class="btn" data-hoy-ir="hoy-ahora"><b>${sep(act.length)}</b> <span>${act.length === 1 ? 'cambio sostenido abierto' : 'cambios sostenidos abiertos'}</span></button>
    <button type="button" class="btn" data-hoy-ir="hoy-atipicos"><b>${sep(n)}</b> <span>${n === 1 ? 'alerta del último día' : 'alertas del último día'}</span></button>`;
  $$('[data-hoy-ir]', atajos).forEach(b => b.onclick = () => {
    const sec = document.getElementById(b.dataset.hoyIr);
    sec.focus({ preventScroll: true });
    sec.scrollIntoView({ behavior: MOV ? 'smooth' : 'auto', block: 'start' });
  });
  /* cifras */
  const c = $('#hoy-cifras', m), tot = Math.abs(r.eur_por_debajo) + r.eur_por_encima || 1;
  c.classList.toggle('quieto', !anim);
  const cuenta = t => act.filter(y => y.tipo === t).length, locAct = new Set(act.filter(y => y.rid).map(y => y.rid).concat(x.filas.map(f => f.rid))).size;
  c.innerHTML = gauge({ n: cuenta('movimiento_zona'), contar: anim, txt: 'zonas que se mueven', sub: 'comunidades enteras, varias semanas', f: cuenta('movimiento_zona') ? 1 : 0, col: 'url(#gEsc)' })
    + gauge({ n: cuenta('cambio_tendencia'), contar: anim, txt: 'tendencias abiertas', sub: 'se alejan semana a semana', f: cuenta('cambio_tendencia') / Math.max(1, act.length), col: 'url(#gradAnillo)' })
    + gauge({ n: cuenta('cambio_nivel'), contar: anim, txt: 'cambios de nivel abiertos', sub: 'venden a otro nivel desde un día', f: cuenta('cambio_nivel') / Math.max(1, act.length), col: 'url(#gradAnillo)' })
    + gauge({ n, contar: anim, txt: n === 1 ? 'día atípico hoy' : 'días atípicos hoy', sub: `${r.alertas_altas} de prioridad alta · ${eurK(r.eur_por_debajo)} en caídas`, f: r.alertas_altas / Math.max(1, n), col: 'url(#gBajaH)' })
    + gauge({ n: r.restaurantes_revisados, contar: anim, txt: 'restaurantes revisados', sub: `${locAct} con algo abierto`, f: locAct / Math.max(1, r.restaurantes_revisados), col: 'url(#gEsc)' });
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
  $('#hoy-lista-s').textContent = n ? `${n} ${n === 1 ? 'día atípico' : 'días atípicos'} de un local y canal, de más a menos prioridad · pulsa uno para ver el detalle` : '';
  if (!n) { h.innerHTML = `<p class="vacio">Ningún restaurante se sale de lo habitual este día. ${x.avisos.length ? 'Lo que se mueve es un día compartido, arriba.' : ''}</p>`; return; }
  h.innerHTML = `<div class="pl-cab" aria-hidden="true"><span>Prioridad</span><span>Restaurante</span><span>Qué pasa</span><span>Impacto en ventas</span><span>Desviación</span><span>Urgencia</span></div>
    <ul>${ver.map(f => { const R = REST.get(f.rid);
      return `<li><button type="button" class="pl-f${f.sube ? ' sube' : ''}" data-fila="${esc(f.id)}" data-id="${esc(f.id)}">
        <span class="pl-p">${anillo(f.puntos, 28, 3, null, f.nivel)}</span>
        <span class="pl-r"><b>${esc(R ? R.n : f.rid)}</b><small>${esc(f.canal)}${f.dias > 1 ? ` · ${f.dias} días` : ''}</small></span>
        <span class="pl-q" title="${esc(f.que)}">${esc(f.que)}</span>
        <span class="pl-eur"><b class="num ${f.eur < 0 ? 'baja-tx' : 'sube-tx'}">${eur(f.eur, true)}</b><small>${periodoImpactoFila(f)}</small></span>
        <span class="pl-pct"><b class="num">${pct(f.pct)}</b><small>${metricaDesviacion(f)}${f.ep && f.dias > 1 ? ' · episodio' : ''}</small></span>
        <span class="pl-u u-${f.urg || 'baja'}">${f.urg ? cap(f.urg) : '—'}</span></button></li>`; }).join('')}</ul>
    ${n > ver.length ? `<button type="button" class="btn pl-mas" data-mas>Ver las ${n} alertas del día</button>` : n > LIM_LISTA ? '<button type="button" class="btn pl-mas" data-menos>Ver solo las primeras</button>' : ''}`;
  $$('[data-fila]', h).forEach(b => b.onclick = () => abrirFila(x.filas.find(f => f.id === b.dataset.fila), b));
  const mas = $('[data-mas]', h), menos = $('[data-menos]', h);
  if (mas) mas.onclick = () => { DIA.mostrar = n; pintarLista(x); };
  if (menos) menos.onclick = () => { DIA.mostrar = LIM_LISTA; pintarLista(x); h.scrollIntoView({ block: 'nearest' }); };
}
/* La red día a día: arriba, toda la red frente a lo habitual (línea; por encima de cero, verde y por debajo, rojo,
   además del signo en el eje). Debajo, cuántas alertas hubo cada día. El día simulado, marcado y con su etiqueta. */
function evolucionRed(host, puntos, anim) {
  if (!host || !puntos.length) { if (host) host.innerHTML = ''; return; }
  const W = Math.max(260, host.clientWidth), IZ = 46, DE = 8, H1 = 150, GAP = 34, H2 = 52, N = puntos.length;
  const X = i => IZ + i * (W - IZ - DE) / Math.max(1, N - 1), bw = (W - IZ - DE) / N;
  const vals = puntos.map(p => p.desviacion_pct), lim = Math.max(4, Math.ceil(Math.max(...vals.map(v => Math.abs(v ?? 0))) / 2) * 2);
  const y0 = 8 + (H1 - 16) / 2, Y = v => y0 - v / lim * ((H1 - 16) / 2);
  const maxA = Math.max(1, ...puntos.map(p => p.alertas)), B = H1 + GAP + H2, A = v => v / maxA * (H2 - 6);
  /* cada tramo con datos se cierra contra el cero por separado: un hueco sin datos no se rellena */
  let linea = '', area = '', tramo = [];
  const cierra = () => { if (tramo.length) { const d = tramo.map((i, k) => (k ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(vals[i]).toFixed(1)).join(''); linea += d; area += `${d}L${X(tramo[tramo.length - 1]).toFixed(1)} ${y0}L${X(tramo[0]).toFixed(1)} ${y0}Z`; } tramo = []; };
  vals.forEach((v, i) => v == null ? cierra() : tramo.push(i)); cierra();
  /* los días sin comparación (ningún local evaluable: festivo, víspera o fecha especial en toda la red) se marcan
     con una franja en vez de dejar la línea cortada sin explicación */
  let huecos = '';
  { let i = 0; while (i < N) { if (vals[i] != null) { i++; continue; } let j = i; while (j + 1 < N && vals[j + 1] == null) j++;
      const xa = X(i) - bw / 2, ancho = X(j) - X(i) + bw;
      huecos += `<rect class="ev-hueco" x="${xa.toFixed(1)}" y="8" width="${ancho.toFixed(1)}" height="${H1 - 16}"/>`;
      i = j + 1; } }
  let barras = '', meses = '';
  puntos.forEach((p, i) => {
    const h = A(p.alertas); if (h) barras += `<rect class="ev-a" x="${(X(i) - bw / 2 + .5).toFixed(1)}" y="${(B - h).toFixed(1)}" width="${Math.max(1, bw - 1).toFixed(1)}" height="${h.toFixed(1)}" rx="1"/>`;
    const d = idxF(p.fecha); if (dt(d).getUTCDate() === 1) meses += `<line class="ev-mes" x1="${X(i).toFixed(1)}" x2="${X(i).toFixed(1)}" y1="4" y2="${B}"/><text class="ev-m" x="${(X(i) + 4).toFixed(1)}" y="${B + 16}">${mes(d)}</text>`;
  });
  const ult = puntos[N - 1], xh = X(N - 1);
  host.innerHTML = `<svg class="ev-svg${anim ? ' entra' : ''}" viewBox="0 0 ${W} ${B + 24}" width="${W}" height="${B + 24}" role="img" aria-label="Toda la red frente a lo habitual y alertas de cada día">
    <defs><clipPath id="evArr"><rect x="0" y="0" width="${W}" height="${y0}"/></clipPath><clipPath id="evAba"><rect x="0" y="${y0}" width="${W}" height="${H1}"/></clipPath></defs>
    ${meses}
    <text class="ev-t" x="${IZ}" y="2" dy="-2">Toda la red frente a lo habitual</text>
    <line class="ev-rej" x1="${IZ}" x2="${W - DE}" y1="${Y(lim).toFixed(1)}" y2="${Y(lim).toFixed(1)}"/><line class="ev-rej" x1="${IZ}" x2="${W - DE}" y1="${Y(-lim).toFixed(1)}" y2="${Y(-lim).toFixed(1)}"/>
    <text class="ev-y" x="${IZ - 6}" y="${(Y(lim) + 4).toFixed(1)}">${pct(lim, 0)}</text><text class="ev-y" x="${IZ - 6}" y="${(y0 + 4).toFixed(1)}">0 %</text><text class="ev-y" x="${IZ - 6}" y="${(Y(-lim) + 4).toFixed(1)}">${pct(-lim, 0)}</text>
    ${huecos}<g class="ev-g"><path class="ev-sube" d="${area}" clip-path="url(#evArr)"/><path class="ev-baja" d="${area}" clip-path="url(#evAba)"/>
    <line class="ev-0" x1="${IZ}" x2="${W - DE}" y1="${y0}" y2="${y0}"/><path class="ev-l" d="${linea}"/></g>
    <text class="ev-t" x="${IZ}" y="${H1 + GAP - 8}">Alertas de cada día (máximo ${maxA})</text>
    <line class="ev-0" x1="${IZ}" x2="${W - DE}" y1="${B}" y2="${B}"/><g class="ev-g2">${barras}</g>
    <line class="ev-hoy" x1="${xh.toFixed(1)}" x2="${xh.toFixed(1)}" y1="4" y2="${B}"/>${ult.desviacion_pct != null ? `<circle class="ev-punto" cx="${xh.toFixed(1)}" cy="${Y(ult.desviacion_pct).toFixed(1)}" r="4.5"/>` : ''}
    <line class="ev-guia" y1="4" y2="${B}" visibility="hidden"/><circle class="ev-bola" r="4" visibility="hidden"/></svg>`;
  const svg = $('svg', host), guia = $('.ev-guia', svg), bola = $('.ev-bola', svg);
  const indice = ev => { const bx = svg.getBoundingClientRect(), x = (ev.clientX - bx.left) / bx.width * W; return Math.max(0, Math.min(N - 1, Math.round((x - IZ) / ((W - IZ - DE) / Math.max(1, N - 1))))); };
  host.onpointermove = ev => {
    const i = indice(ev), p = puntos[i];
    guia.setAttribute('visibility', 'visible'); guia.setAttribute('x1', X(i)); guia.setAttribute('x2', X(i));
    if (p.desviacion_pct != null) { bola.setAttribute('visibility', 'visible'); bola.setAttribute('cx', X(i)); bola.setAttribute('cy', Y(p.desviacion_pct)); } else bola.setAttribute('visibility', 'hidden');
    tip.ver(`<b>${cap(DSEM[dt(idxF(p.fecha)).getUTCDay()])} ${fecha(idxF(p.fecha))}</b><br>${p.desviacion_pct == null ? 'Sin comparación: el calendario explica el día en toda la red' : `Toda la red: ${pct(p.desviacion_pct)} frente a lo habitual`}<br>${p.alertas} ${p.alertas === 1 ? 'alerta' : 'alertas'}: ${p.caidas} ${p.caidas === 1 ? 'caída' : 'caídas'} y ${p.subidas} ${p.subidas === 1 ? 'subida' : 'subidas'}`, ev.clientX, ev.clientY);
  };
  host.onpointerleave = () => { guia.setAttribute('visibility', 'hidden'); bola.setAttribute('visibility', 'hidden'); tip.fuera(); };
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
      <div class="c-txt"><span class="num-paso">${k + 1} de ${n} · prioridad ${nivelAlerta(a, sc)} · ${sc}</span><h3>${esc(a.titulo)}</h3><p>${esc(fraseIA(a))}</p>
        <div class="g-ley c-ley"><span><i class="l-real"></i>Ventas de cada día</span><span><i class="l-esp"></i>Lo habitual</span><span><i class="l-banda"></i>Margen normal</span></div>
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
  const cab = n => `<div class="guia-cab"><span class="spot-ia">${ic('chispa', 16)}</span><div><h2 class="h2">Briefing del día</h2><span class="sub">Preparado por la IA · ${n} ${n === 1 ? 'día atípico' : 'días atípicos'} del último día, de más a menos prioritario. Pasa la carta y va al final del mazo.</span></div>`;
  if (!BARAJA) { g.innerHTML = cab(DIA.datos ? Math.min(BARAJA_N, DIA.datos.filas.length) : 0) + `</div><p class="sub guia-carga"><span class="puntos-esc"><i></i><i></i><i></i></span> Preparando las cartas del día…</p>`; return; }
  const N = GUIA_N(); K.paso = ((K.paso % N) + N) % N;
  g.innerHTML = cab(BARAJA.length) + `<div class="nav-b"><button type="button" class="ib" data-mov="-1" aria-label="Carta anterior">${ic('izq', 16, 2.4)}</button><div class="pasos-d">${Array.from({ length: N }, (_, k) => `<button type="button" data-ir="${k}" aria-label="${k < N - 1 ? 'Alerta ' + (k + 1) : 'Resumen'}"></button>`).join('')}</div><button type="button" class="ib" data-mov="1" aria-label="Siguiente carta">${ic('dcha', 16, 2.4)}</button></div></div>
    <div class="baraja" tabindex="-1">${Array.from({ length: N }, (_, k) => cartaHTML(k)).join('')}</div><span class="asa" aria-hidden="true"></span>`;
  ordenarBaraja(false);
  $$('.carta-b [data-g]', g).forEach(h => requestAnimationFrame(() => { const a = POR_ID.get(h.dataset.g); area(h, a, { modo: modoInicial(a), H: 230, clave: 'guia', sinFest: true }); }));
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
