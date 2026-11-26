/* Vista «Alertas»: listado de alertas. */
/* ---------- Alertas: tarjetas de cristal; se busca y filtra desde el asistente */
function vAlertas(m) {
  if (H.modo === 'tabla') return vHistorico(m);
  m.innerHTML = `<header class="cab-vista"><div><h1 class="titulo">Alertas</h1><p class="sub" id="al-n"></p></div>
      <div class="acc">${pestanasAlertas()}<label class="orden-alertas">Ordenar por <select id="al-orden"><option value="prioridad">Prioridad</option><option value="desviacion">Desviación (%)</option></select></label><button type="button" class="btn" id="b-filt2">${ic('filtro', 16)} Filtros</button><button type="button" class="btn" id="b-buscar">${ic('lupa', 16)} Buscar</button></div></header>
    <div class="activos" id="activos"></div><div class="mosaico" id="mos"></div>`;
  conectarPestanas(m);
  $('#b-filt2', m).onclick = ev => { ev.stopPropagation(); verFiltros(!K.verFiltros); };
  $('#b-buscar', m).onclick = () => { const b = $('.bot-btn'); if (b && b.getAttribute('aria-expanded') !== 'true') b.click(); };
  $('#al-orden', m).onchange = () => pintarMosaico(false);
  pintarMosaico(true);
}
function pintarMosaico(animar) {
  const host = $('#mos'); if (!host) return; const L = listaAlertas($('#al-orden')?.value), ab = L.filter(x => x.a.estado === 'abierta'), ce = L.filter(x => x.a.estado !== 'abierta'), act = filtrosActivos();
  $('#al-n').textContent = `${L.length === 1 ? '1 alerta' : L.length + ' alertas'}${act.length ? ' con tus filtros' : ''}. Pulsa una para abrirla; la prioridad es el número del anillo.${D.sinteticos ? '' : ' Los importes están escalados por restaurante.'}`;
  $('#activos').innerHTML = act.map(k => `<span class="f-activo">${esc(NOMBRE_F[k](E.filtro[k]))}<button type="button" data-quita="${k}" aria-label="Quitar">${ic('cerrar', 11, 3)}</button></span>`).join('') + (act.length ? `<button type="button" class="chip-b" data-quita="*">Limpiar</button>` : '');
  conectarQuitar($('#activos'), () => { sincronizarFiltros(); pintarOrnamento(); pintarMosaico(true); });
  const t = ({ a, sc }, i) => `<button type="button" class="tarj${animar ? ' entra' : ''}${a.estado === 'abierta' ? ' abierta' : ''}" data-id="${a.alerta_id}" style="animation-delay:${Math.min(i, 12) * 35}ms">
      <span class="fila">${anillo(sc, 54, 5)}<span class="t">${esc(a.titulo)}</span></span>
      <span class="meta">${a.estado === 'abierta' ? `<span class="chip ab">Abierta · ${a.dias} d</span>` : `<span>${fecha(a.t0)} – ${fecha(a.t1)}</span>`}<span>${tipoTxt(a)} · ${esc(a.canal)}</span><span class="lugar">${esc(etiquetaR(a.restaurante_id))}</span>${E.hechas.has(a.alerta_id) ? `<span class="chip ok">${ic('ok', 10, 3)} Plan en marcha</span>` : ''}</span>
      <span class="pie"><span class="imp num" style="color:${colImp(a.impacto_eur)}">${eurK(a.impacto_eur)} · ${pct(a.desviacion_pct)}</span>${spark(a, 160, 40)}</span></button>`;
  const tarjetas = (lista, inicio) => {
    const grupos = new Map();
    for (const item of lista) {
      const { a } = item;
      const clave = D.sinteticos ? a.alerta_id : `${a.restaurante_id}|${a.t1}`;
      if (!grupos.has(clave)) grupos.set(clave, []);
      grupos.get(clave).push(item);
    }
    let i = inicio;
    return [...grupos.values()].map(grupo => {
      if (new Set(grupo.map(({ a }) => a.canal)).size < 2) return grupo.map(item => t(item, i++)).join('');
      const { a } = grupo[0];
      return `<section class="grupo-canales"><h3>${esc(etiquetaR(a.restaurante_id))} · ${fecha(a.t1)}</h3>${grupo.map(item => t(item, i++)).join('')}</section>`;
    }).join('');
  };
  host.classList.toggle('quieto', !animar);
  /* los cambios sostenidos y las zonas abiertos, los mismos que cuenta Hoy; con filtros, solo los días atípicos */
  const cam = act.length ? [] : tiposActivos();
  host.innerHTML = (cam.length ? `<h2 class="grupo-e">Cambios y zonas abiertos · ${cam.length}</h2><div class="ah-g al-cambios">${cam.map(cartaTipo).join('')}</div>` : '')
    + (L.length ? (ab.length ? `<h2 class="grupo-e">Días atípicos abiertos · ${ab.length}</h2>${tarjetas(ab, 0)}` : '') + (ce.length ? `<h2 class="grupo-e">Días atípicos cerrados · ${ce.length}</h2>${tarjetas(ce, ab.length)}` : '')
    : '<div class="ventana vacio"><b>Ninguna alerta con esos filtros.</b><br>Prueba a quitar alguno o escribe otra cosa.</div>');
  $$('[data-tipo-id]', host).forEach(b => b.onclick = () => abrirTipo(b.dataset.tipoId));
  $$('.tarj', host).forEach(b => {
    b.onclick = () => abrirAlerta(b.dataset.id, b);
    b.onpointermove = ev => { const r = b.getBoundingClientRect(); b.style.setProperty('--mx', ev.clientX - r.left + 'px'); b.style.setProperty('--my', ev.clientY - r.top + 'px'); };
    b.addEventListener('animationend', () => b.classList.remove('entra'), { once: true });
  });
}

/* ---------- Histórico: tabla paginada con las columnas de la entrega.
   Con `vigia servir` consulta /api/historico (todas las alertas hasta el día simulado); abierta como fichero,
   usa las alertas que lleva la app. Nunca muestra fechas posteriores al día simulado. */
const H = { modo: 'tarjetas', desde: '', hasta: '', com: '', prov: '', canal: '', q: '', importantes: false, orden: 'prioridad', pagina: 1, por: 50, dia: null, origen: null, filas: [], total: 0, pide: 0 };
const H_ORDEN = [['prioridad', 'Prioridad'], ['impacto', 'Impacto'], ['score', 'Score'], ['fecha', 'Fecha']];
const H_CANALES = [['sala', 'Sala'], ['domicilio', 'Domicilio'], ['autoking', 'Autoking']];
const isoTxt = s => { if (!s) return '—'; const d = new Date(s.slice(0, 10) + 'T00:00:00Z'); return `${d.getUTCDate()} ${MES[d.getUTCMonth()]} ${d.getUTCFullYear()}`; };
const pestanasAlertas = () => `<span class="pest-al" role="tablist" aria-label="Cómo ver las alertas">${[['tarjetas', 'Tarjetas'], ['tabla', 'Histórico']].map(([k, n]) => `<button type="button" role="tab" data-modo="${k}" aria-selected="${H.modo === k}" class="${H.modo === k ? 'on' : ''}">${n}</button>`).join('')}</span>`;
function conectarPestanas(m) { $$('[data-modo]', m).forEach(b => b.onclick = () => { if (H.modo === b.dataset.modo) return; H.modo = b.dataset.modo; vAlertas(m); }); }

/* Origen de los datos: la API si responde; si no, las alertas de la app */
async function origenHist() {
  if (H.origen) return H.origen;
  await SRV.listo;
  if (SRV.on) {
    try {
      const r = await fetch('/api/estado', { cache: 'no-store' });
      const j = r.ok ? await r.json() : null;
      if (j && j.dia_simulado) return (H.origen = { api: true, dia: j.dia_simulado, primera: j.primera_fecha, sinteticos: !!j.sinteticos });
    } catch (e) { }
  }
  return (H.origen = { api: false, dia: D.hasta, primera: D.f0 });
}
/* Las alertas de la app, con los campos de la entrega */
const H_LOCAL = () => TOP.map(a => {
  const sc = scoreDe(a), f = String(a.fecha_fin || '').slice(0, 10);
  return { alerta_id: a.alerta_id, restaurante_id: a.restaurante_id, fecha: f, canal: sinTilde(a.canal), tipo: a.direccion === 'subida' ? 'subida' : 'caida', score: a.score,
    impacto_eur: a.impacto_eur, prioridad: nivelTxt(sc), prioridad_puntos: sc, explicacion_corta: fraseIA(a), explicacion: a.explicacion, recomendacion: a.recomendacion,
    ventas: a.real_eur, ventas_esperadas: a.esperado_eur, desviacion_pct: a.desviacion_pct, metrica: a.metrica, local: a };
});
function paramsHist(pagina, por) {
  const p = { fecha: H.dia, orden: H.orden, pagina, por_pagina: por };
  if (H.desde) p.desde = H.desde; if (H.hasta) p.hasta = H.hasta;
  if (H.com) p.comunidad = H.com; if (H.prov) p.provincia = H.prov; if (H.canal) p.canal = H.canal;
  if (H.q.trim()) p.buscar = H.q.trim(); if (H.importantes) p.prioridad = 'alta';
  return p;
}
function filtrarLocal() {
  const q = sinTilde(H.q.trim()), campo = { prioridad: 'prioridad_puntos', impacto: 'impacto_eur', score: 'score', fecha: 'fecha' }[H.orden];
  return H_LOCAL().filter(x => {
    const r = REST.get(x.restaurante_id) || {};
    return x.fecha && x.fecha <= H.dia && (!H.desde || x.fecha >= H.desde) && (!H.hasta || x.fecha <= H.hasta) && (!H.com || r.com === H.com) && (!H.prov || r.prov === H.prov)
      && (!H.canal || x.canal === H.canal) && (!q || sinTilde(x.restaurante_id).includes(q)) && (!H.importantes || x.prioridad === 'alta');
  }).sort((x, y) => (y[campo] > x[campo]) - (y[campo] < x[campo]) || (x.alerta_id < y.alerta_id ? -1 : 1));
}
async function pedirHist(pagina, por) {
  const o = await origenHist();
  if (!o.api) { const L = filtrarLocal(); return { total: L.length, alertas: L.slice((pagina - 1) * por, pagina * por) }; }
  const r = await fetch('/api/historico?' + new URLSearchParams(paramsHist(pagina, por)), { cache: 'no-store' });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || 'HTTP ' + r.status);
  return j;
}

function vHistorico(m) {
  m.innerHTML = `<header class="cab-vista"><div><h1 class="titulo">Alertas</h1><p class="sub" id="hi-n">Cargando el histórico…</p></div>
      <div class="acc">${pestanasAlertas()}<button type="button" class="btn" id="hi-csv">${ic('abajo', 16)} Descargar CSV</button></div></header>
    <div class="ventana hi-filtros" id="hi-f"></div><div class="hi-tabla" id="hi-t"></div><nav class="hi-pag" id="hi-p" aria-label="Páginas"></nav>`;
  conectarPestanas(m);
  $('#hi-csv', m).onclick = descargarHist;
  origenHist().then(o => {
    H.dia = o.dia; if (H.hasta > o.dia) H.hasta = o.dia; if (H.desde > o.dia) H.desde = '';
    pintarFiltrosHist(o); pintarHist();
  });
}
function pintarFiltrosHist(o) {
  const host = $('#hi-f'); if (!host) return;
  const sel = (id, n, ops, v, todas) => `<label class="hi-c"><span>${n}</span><select id="${id}"><option value="">${todas}</option>${ops.map(([k, t]) => `<option value="${esc(k)}"${k === v ? ' selected' : ''}>${esc(t)}</option>`).join('')}</select></label>`;
  host.innerHTML = `<label class="hi-c"><span>Desde</span><input type="date" id="hi-desde" min="${o.primera}" max="${o.dia}" value="${H.desde}"></label>
    <label class="hi-c"><span>Hasta</span><input type="date" id="hi-hasta" min="${o.primera}" max="${o.dia}" value="${H.hasta}"></label>
    ${sel('hi-com', 'Comunidad', COMS.filter(c => c !== SIN_UBI).map(c => [c, c]), H.com, 'Todas')}
    ${sel('hi-prov', 'Provincia', provinciasDe(H.com).filter(c => c !== SIN_UBI).map(p => [p, p]), H.prov, 'Todas')}
    ${sel('hi-canal', 'Canal', H_CANALES, H.canal, 'Todos')}
    <label class="hi-c hi-q"><span>Restaurante</span><input type="search" id="hi-q" placeholder="R001" autocomplete="off" value="${esc(H.q)}"></label>
    <label class="hi-c"><span>Ordenar por</span><select id="hi-orden">${H_ORDEN.map(([k, t]) => `<option value="${k}"${k === H.orden ? ' selected' : ''}>${t}</option>`).join('')}</select></label>
    <label class="hi-sw"><input type="checkbox" id="hi-imp"${H.importantes ? ' checked' : ''}><span class="sw" aria-hidden="true"></span>Solo las más importantes</label>`;
  const cambia = () => { H.pagina = 1; pintarHist(); };
  const fecha = (id, k) => $(id, host).onchange = ev => { let v = ev.target.value; if (v && v > o.dia) v = o.dia; if (v && v < o.primera) v = o.primera; ev.target.value = H[k] = v; cambia(); };
  fecha('#hi-desde', 'desde'); fecha('#hi-hasta', 'hasta');
  $('#hi-com', host).onchange = ev => { H.com = ev.target.value; if (!provinciasDe(H.com).includes(H.prov)) H.prov = ''; pintarFiltrosHist(o); cambia(); };
  $('#hi-prov', host).onchange = ev => { H.prov = ev.target.value; cambia(); };
  $('#hi-canal', host).onchange = ev => { H.canal = ev.target.value; cambia(); };
  $('#hi-orden', host).onchange = ev => { H.orden = ev.target.value; cambia(); };
  $('#hi-imp', host).onchange = ev => { H.importantes = ev.target.checked; cambia(); };
  let tm; $('#hi-q', host).oninput = ev => { clearTimeout(tm); tm = setTimeout(() => { H.q = ev.target.value; cambia(); }, 250); };
}
async function pintarHist() {
  const host = $('#hi-t'); if (!host) return;
  const n = ++H.pide;
  let res;
  try { res = await pedirHist(H.pagina, H.por); } catch (e) {
    if (n !== H.pide) return;
    host.innerHTML = `<div class="ventana vacio"><b>No se pudo leer el histórico.</b><br>${esc(e.message)}</div>`; $('#hi-p').innerHTML = ''; return;
  }
  if (n !== H.pide || !$('#hi-t')) return;
  H.filas = res.alertas; H.total = res.total;
  const paginas = Math.max(1, Math.ceil(res.total / H.por));
  if (H.pagina > paginas) { H.pagina = paginas; return pintarHist(); }
  const o = H.origen;
  $('#hi-n').textContent = `${res.total === 1 ? '1 alerta' : sep(res.total) + ' alertas'} hasta el ${isoTxt(H.dia)}${H.importantes ? ', solo las de prioridad alta' : ''}. Pulsa una fila para abrirla.${o.api ? '' : ' Abierta sin servidor: solo están las alertas que lleva la app.'}${D.sinteticos || o.sinteticos ? '' : ' Los importes están escalados por restaurante.'}`;
  host.innerHTML = res.alertas.length ? `<table><thead><tr><th scope="col">Prioridad</th><th scope="col">Restaurante</th><th scope="col">Fecha</th><th scope="col">Canal</th><th scope="col">Tipo</th><th scope="col" class="n">Desviación</th><th scope="col" class="n">Impacto en ventas</th><th scope="col">Explicación</th></tr></thead>
    <tbody>${res.alertas.map((x, i) => `<tr tabindex="0" data-h="${i}" aria-label="Abrir la alerta de ${esc(x.restaurante_id)} del ${isoTxt(x.fecha)}">
      <td><span class="hi-prio ${esc(x.prioridad)}">${Math.round(x.prioridad_puntos ?? 0)}<small>${esc(x.prioridad)}</small></span></td>
      <td><b>${esc(x.restaurante_id)}</b><small>${esc((REST.get(x.restaurante_id) || {}).prov || SIN_UBI)}</small></td>
      <td class="nw">${isoTxt(x.fecha)}</td><td>${esc(canalTxt(x.canal))}</td>
      <td class="${x.tipo === 'caida' ? 'baja-tx' : 'sube-tx'}">${x.tipo === 'caida' ? 'Caída' : 'Subida'}</td>
      <td class="n nw"><b class="num">${pct(x.desviacion_pct)}</b><small>${metricaDesviacion(x)}</small></td>
      <td class="n nw"><b class="num" style="color:${colImp(x.impacto_eur)}">${eur(x.impacto_eur, true)}</b><small>${x.local?.dias > 1 ? 'Acumulado' : 'Del día'}</small></td>
      <td class="hi-tx">${esc(numEs(x.explicacion_corta || x.explicacion))}</td></tr>`).join('')}</tbody></table>`
    : '<div class="ventana vacio"><b>Ninguna alerta con esos filtros.</b><br>Prueba a ampliar las fechas o a quitar algún filtro.</div>';
  $$('tr[data-h]', host).forEach(tr => {
    const abrir = () => abrirHist(H.filas[+tr.dataset.h], tr);
    tr.onclick = abrir; tr.onkeydown = ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); abrir(); } };
  });
  const p = $('#hi-p');
  p.innerHTML = res.total > H.por ? `<button type="button" class="btn" data-pg="-1"${H.pagina <= 1 ? ' disabled' : ''}>Anterior</button><span>Página ${H.pagina} de ${paginas}</span><button type="button" class="btn" data-pg="1"${H.pagina >= paginas ? ' disabled' : ''}>Siguiente</button>` : '';
  $$('[data-pg]', p).forEach(b => b.onclick = () => { H.pagina += +b.dataset.pg; pintarHist().then(() => $('#hi-t')?.scrollIntoView({ block: 'start', behavior: MOV ? 'smooth' : 'auto' })); });
}

/* Pulsar una fila: el detalle completo si la alerta va en la app; si no, su ficha con la serie del servidor */
function abrirHist(x, origen) {
  if (!x) return;
  if (H.origen?.api && x.alerta_id) return abrirAlertaAPI(x, origen);
  const canal = canalTxt(x.canal);
  const a = x.local || TOP.find(t => t.restaurante_id === x.restaurante_id && t.canal === canal && String(t.fecha_inicio).slice(0, 10) <= x.fecha && x.fecha <= String(t.fecha_fin).slice(0, 10));
  if (a) return abrirAlerta(a.alerta_id, origen);
  const lat = $('#lateral');
  lat.innerHTML = `<div class="panel hi-ficha"><header><div><p class="sub">${esc(etiquetaR(x.restaurante_id))}</p><h2>${esc(canal)} · ${isoTxt(x.fecha)}</h2></div><button type="button" class="ib" id="hi-cerrar" aria-label="Cerrar">${ic('cerrar', 16, 2.6)}</button></header>
    <div class="hi-cifras"><div><span>Ventas</span><b class="num">${eur(x.ventas)}</b></div><div><span>Lo habitual</span><b class="num">${eur(x.ventas_esperadas)}</b></div><div><span>Desviación · ${metricaDesviacion(x)}</span><b class="num">${pct(x.desviacion_pct)}</b></div><div><span>Impacto en ventas del día</span><b class="num" style="color:${colImp(x.impacto_eur)}">${eur(x.impacto_eur, true)}</b></div></div>
    <p class="hi-chips"><span class="chip">${x.tipo === 'caida' ? 'Caída' : 'Subida'}</span><span class="chip">Prioridad ${esc(x.prioridad)} · ${Math.round(x.prioridad_puntos ?? 0)}</span><span class="chip">Score ${coma(+x.score || 0, 1)}</span></p>
    <div class="hi-graf" id="hi-graf"><p class="sub">Cargando las ventas de los días anteriores…</p></div>
    <h3>Qué ha pasado</h3><p>${esc(numEs(x.explicacion))}</p><h3>Qué conviene revisar</h3><p>${esc(x.recomendacion)}</p></div>`;
  lat.classList.add('on'); $('#velo')?.classList.add('on'); document.body.classList.add('con-detalle');
  $('#hi-cerrar', lat).onclick = cerrarAlerta; $('#hi-cerrar', lat).focus({ preventScroll: true });
  if (!H.origen?.api) { $('#hi-graf', lat).innerHTML = ''; return; }
  fetch('/api/serie?' + new URLSearchParams({ fecha: H.dia, restaurante: x.restaurante_id, canal: x.canal, hasta: x.fecha }), { cache: 'no-store' })
    .then(r => r.ok ? r.json() : Promise.reject()).then(j => { const g = $('#hi-graf'); if (g) g.innerHTML = grafHist(j.puntos, x.fecha); })
    .catch(() => { const g = $('#hi-graf'); if (g) g.innerHTML = '<p class="sub">No se pudo leer la serie.</p>'; });
}
/* Ventas frente a lo habitual en los días previos a la alerta */
function grafHist(ps, dia) {
  const W = 560, Hh = 170, pad = 8, vals = ps.flatMap(p => [p.ventas, p.ventas_esperadas]).filter(v => v != null);
  if (!vals.length) return '';
  const max = Math.max(...vals) * 1.08 || 1, x = i => pad + i * (W - 2 * pad) / Math.max(1, ps.length - 1), y = v => Hh - pad - v / max * (Hh - 2 * pad);
  const linea = k => { let d = '', pen = false; ps.forEach((p, i) => { if (p[k] == null) { pen = false; return; } d += (pen ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(p[k]).toFixed(1); pen = true; }); return d; };
  const i = ps.findIndex(p => p.fecha === dia), p = ps[i];
  return `<svg viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Ventas de los ${ps.length} días hasta la alerta frente a lo habitual"><path d="${linea('ventas_esperadas')}" class="hi-esp"/><path d="${linea('ventas')}" class="hi-real"/>${p && p.ventas != null ? `<circle cx="${x(i)}" cy="${y(p.ventas)}" r="5" class="hi-pt"/>` : ''}</svg>
    <p class="hi-ley"><span class="r"></span>Ventas <span class="e"></span>Lo habitual · ${isoTxt(ps[0].fecha)} – ${isoTxt(ps[ps.length - 1].fecha)}</p>`;
}

/* Descarga lo filtrado en CSV. Se genera en el navegador: no sale del equipo */
async function descargarHist() {
  const b = $('#hi-csv'); if (!b || b.disabled) return; b.disabled = true;
  try {
    const o = await origenHist(); let filas = [];
    if (!o.api) filas = filtrarLocal();
    else for (let pg = 1; ; pg++) { const j = await pedirHist(pg, 200); filas = filas.concat(j.alertas); if (filas.length >= j.total || !j.alertas.length) break; }
    const cols = ['restaurante_id', 'fecha', 'canal', 'tipo', 'score', 'impacto_eur', 'prioridad', 'explicacion', 'recomendacion'];
    const celda = v => { const s = v == null ? '' : String(v); return /[",;\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
    const csv = [cols.join(','), ...filas.map(x => cols.map(c => celda(x[c])).join(','))].join('\n');
    const url = URL.createObjectURL(new Blob(['﻿' + csv], { type: 'text/csv;charset=utf-8' }));
    const enl = Object.assign(document.createElement('a'), { href: url, download: `vigia_alertas_hasta_${H.dia}.csv` });
    document.body.appendChild(enl); enl.click(); enl.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
    aviso(`${filas.length === 1 ? '1 alerta descargada' : sep(filas.length) + ' alertas descargadas'} en CSV`);
  } catch (e) { aviso('No se pudo descargar el CSV', null, 'cerrar'); }
  finally { b.disabled = false; }
}
