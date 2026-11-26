/* Detalle de una alerta: contexto, plan, panel e índice. */
/* ---------------------------------------------------------------- contexto, plan de la IA y textos */
const MOTIVO = { calendario: 'Festivo y víspera', apertura: 'Apertura', cierre: 'Cierre', reforma: 'Obras o reforma', compartido: 'Evento compartido', pequeno: 'Tamaño mínimo', variabilidad: 'Fuera de lo normal', comparables: 'Restaurantes comparables' };
function contexto(a) {
  /* alerta del día simulado: las comprobaciones vienen hechas en la propia alerta */
  if (a.motivos && a.motivos.length) return a.motivos.map(x => [MOTIVO[x.regla] || x.regla, numEs(x.texto)]);
  const out = [];
  const reto = 'comunidad_pct' in a;
  out.push([reto ? 'Toda la cadena en ' + String(a.canal).toLowerCase() : 'Restaurantes comparables', a.comparables_pct == null ? 'sin dato' : pct(a.comparables_pct) + ', ya descontado']);
  if (reto) out.push(['Restaurantes de su comunidad', a.comunidad_pct == null ? 'sin dato' : pct(a.comunidad_pct) + ', mismo canal']);
  const fest = D.fest.map(f => [f[0] + D.i0, f[1]]).filter(f => f[0] >= a.t0 && f[0] <= a.t1).map(f => f[1]);
  out.push(['Festivos en el periodo', fest.length ? fest.join(', ') + ', ajustado' : 'ninguno']);
  if (reto && a.calendario) out.push(['Calendario', 'coincide con ' + a.calendario]);
  const camp = D.camp.map(c => [c[0] + D.i0, c[1] + D.i0, c[2]]).filter(c => c[1] >= a.t0 && c[0] <= a.t1).map(c => c[2]);
  out.push(['Campañas activas', camp.length ? camp.join(', ') + ', descontada' : 'ninguna']);
  out.push(['Estacionalidad', 'incluida en lo habitual']);
  out.push(['Otros canales del local', a.canales_afectados ? 'también: ' + a.canales_afectados : (a.canal === 'Todos los canales' ? 'afecta al total del local' : 'sin ninguna alerta')]);
  return out;
}
/* comunidad, tipo de local y ubicación, si se conocen */
const lugarDetalle = a => { const r = REST.get(a.restaurante_id) || {}; return [r.com !== r.prov && r.com !== SIN_UBI ? r.com : null, r.tipTxt, r.ubiTxt && r.ubi !== 'ordinal' ? r.ubiTxt : null].filter(Boolean).map(x => ' · ' + esc(x)).join(''); };
function planIA(a) { return E.planes[a.alerta_id] || planBase(a); }
function planBase(a) {
  const sube = a.impacto_eur > 0;
  const pasos = [
    { k: 'asignar', t: `Asignar a la responsable de la zona ${a.zona}`, d: 'Recibe el resumen con las cifras y el gráfico.' },
    /* lo que hay que revisar ya va en «Qué conviene revisar», encima del plan: el paso no lo repite */
    a.recomendacion ? { k: 'revisar', t: 'Revisarlo con el gerente del local', d: 'Lo de «Qué conviene revisar», esta semana.' }
      : { k: 'revisar', t: 'Revisarlo con el gerente del local', d: 'Tarea para esta semana.' },
    { k: 'seguir', t: 'Volver a mirarlo en 7 días', d: a.estado !== 'abierta' ? 'Comprobar que se mantiene en su nivel.' : sube ? 'Si se mantiene, ver qué lo explica y si se puede llevar a locales parecidos.' : 'Si no recupera al menos la mitad, sube a la dirección de zona.' },
  ];
  return pasos;
}
/* «1. Acción | detalle» (o «—») en tres líneas; si la respuesta no trae tres pasos, no se usa */
function leerPlan(txt) {
  const ks = ['asignar', 'revisar', 'seguir'];
  const ps = String(txt || '').split('\n').map(l => l.match(/^\s*\d[.)]\s*(.+)$/)).filter(Boolean).map(m => m[1].split(/\s*(?:\||—)\s*/));
  return ps.length >= 3 ? ps.slice(0, 3).map((p, i) => ({ k: ks[i], t: p[0].replace(/[*_]/g, '').replace(/\.$/, ''), d: (p.slice(1).join(' ') || '').replace(/[*_]/g, '') })) : null;
}
async function replanear(a, txt) {
  if (SRV.ia) {
    try {
      const r = await api('/api/interfaz/copilot', { pregunta: `Rehaz el plan de tres pasos para esta alerta teniendo en cuenta esta indicación: «${txt}». Responde solo con tres líneas, sin introducción, con el formato «1. Acción | detalle breve».`, alerta_id: a.alerta_id });
      const p = leerPlan(r.texto); if (p) return { pasos: p, ia: true };
    } catch (e) { /* sin servidor: se sigue con el plan adaptado */ }
  }
  const b = planBase(a);
  return { pasos: [b[0], { ...b[1], d: `Teniendo en cuenta: «${txt}».` }, b[2]], ia: false };
}
function correo(a) { return `Asunto: ${a.titulo}\n\nHola:\n\n${a.explicacion}\n\n¿Puedes revisar esta semana lo siguiente? ${a.recomendacion}\n\nGracias.`; }
function textoInforme() {
  const lin = [`Resumen de la semana del ${fecha(D.semA[D.semA.length - 1])} al ${fecha(D.hoy)}`, '',
    `La red vendió ${eur(D.semR[D.semR.length - 1])} esta semana, ${pct(D.sem[D.sem.length - 1])} frente a lo habitual (${pct(red4)} en cuatro semanas).`,
    `Hay ${ABIERTAS.length} alertas abiertas; las caídas acumulan ${eur(sumCaidas)}.`, '', 'Prioridades:'];
  ABIERTAS.forEach((a, i) => lin.push(`${i + 1}. ${a.titulo}. ${eur(a.impacto_eur)}. Qué revisar: ${a.recomendacion}`));
  return lin.join('\n');
}

/* ---------------------------------------------------------------- alertas de la API (día simulado e histórico)
   abrirAlertaAPI(alerta, origen) abre el detalle de cualquier alerta del contrato (/api/dia, /api/historico…):
   pide su serie (ventas y tickets con banda y días no evaluables) y los otros canales del local ese día. */
function episodioDeAPI(a) {
  const r = REST.get(a.restaurante_id) || {}, sube = a.tipo === 'subida', canal = canalTxt(a.canal), t1 = idxF(a.fecha), dias = a.dias_seguidos || 1;
  const tk = a.tickets_esperados ? (a.tickets / a.tickets_esperados - 1) * 100 : 0;
  const tm = a.tickets && a.tickets_esperados && a.ventas_esperadas ? ((a.ventas / a.tickets) / (a.ventas_esperadas / a.tickets_esperados) - 1) * 100 : 0;
  const lgTk = Math.abs(Math.log1p(tk / 100) || 0), lgTm = Math.abs(Math.log1p(tm / 100) || 0);
  return { alerta_id: a.alerta_id, restaurante_id: a.restaurante_id, restaurante: r.n || a.restaurante_id, marca: 'Burger King', pais: 'ES',
    provincia: r.prov || SIN_UBI, zona: r.com || SIN_UBI, tipologia: r.tip || '', canal, metrica: a.metrica,
    titulo: `${canal} de ${r.n || a.restaurante_id}: ${sube ? 'sube' : 'cae'} ${pctSin(a.desviacion_pct)} el ${fecha(t1, true)}`,
    tipo_alerta: 'puntual', direccion: sube ? 'subida' : 'caída', estado: !DIA.fecha || a.fecha >= DIA.fecha ? 'abierta' : 'cerrada', dias, t0: t1 - dias + 1, t1, td: t1,
    real_eur: a.ventas, esperado_eur: a.ventas_esperadas, desviacion_pct: a.desviacion_pct, desviacion_actual_pct: a.desviacion_pct,
    impacto_eur: a.impacto_eur, impacto_diario_eur: a.impacto_eur, impacto_proyectado_4s_eur: null,
    palanca: lgTk >= 2 * lgTm ? 'tickets' : lgTm >= 2 * lgTk ? 'ticket_medio' : 'ambos', tickets_pct: tk, ticket_medio_pct: tm,
    comparables_pct: null, calendario: '', canales_afectados: (a.canales_afectados || []).map(canalTxt).join(', '),
    confianza: cap(a.confianza), confianza_motivo: ((a.motivos || []).find(m => m.regla === 'variabilidad') || {}).texto || '',
    motivos: a.motivos || [], explicacion: numEs(a.explicacion), explicacion_breve: numEs(a.explicacion_corta), recomendacion: a.recomendacion,
    score: a.prioridad_puntos, prioridad: cap(a.prioridad), urgencia: cap(a.urgencia),
    racha_dias: dias, canales_dia: 1 + (a.canales_afectados || []).length, repeticiones_recientes: null, severidad: 0, persistencia: dias, alertas_previas_12m: 0, n_restaurantes: 1, agrupada_en: '', _api: a };
}
async function prepararAPI(a) {
  const ya = POR_ID.get(a.alerta_id);
  if (ya && ya._puntos && D.win[a.alerta_id]) return ya;
  const dia = DIA.fecha && DIA.fecha >= a.fecha ? DIA.fecha : a.fecha;
  const desde = [DIA.min, D.f0, masDias(a.fecha, -56)].filter(Boolean).sort().pop(), hasta = [dia, masDias(a.fecha, 35)].sort()[0];
  const q = `fecha=${dia}&restaurante=${a.restaurante_id}`;
  const [s, rest] = await Promise.all([leerJSON(`/api/serie?${q}&canal=${a.canal}&desde=${desde}&hasta=${hasta}`),
    leerJSON(`/api/restaurante?fecha=${dia}&id=${a.restaurante_id}`).catch(() => null)]);
  const red = leerJSON(`/api/red?fecha=${a.fecha}&desde=${a.fecha}`).catch(() => null);
  const otros = await Promise.all(((rest && rest.restaurante.canales) || []).filter(c => c !== a.canal).map(c =>
    leerJSON(`/api/serie?${q}&canal=${c}&desde=${a.fecha}&hasta=${a.fecha}`).then(x => ({ canal: c, p: x.puntos[0] })).catch(() => null)));
  const p = s.puntos, r = p.map(x => x.ventas == null ? null : Math.round(x.ventas)), e = p.map(x => x.ventas_esperadas == null ? null : Math.round(x.ventas_esperadas));
  const obj = episodioDeAPI(a), i0 = idxF(p[0].fecha), pre = r.map((v, i) => v != null && e[i] != null && i0 + i < obj.t0 ? v - e[i] : null).filter(v => v != null);
  const med = pre.reduce((x, y) => x + y, 0) / Math.max(1, pre.length);
  D.win[a.alerta_id] = { i0, r, e, sd: pre.length >= 6 ? Math.round(Math.sqrt(pre.reduce((x, y) => x + (y - med) ** 2, 0) / pre.length)) : 0 };
  obj._puntos = p; obj._otros = otros.filter(Boolean); obj._red = contextoRed(await red, a);
  SERIES.delete(a.alerta_id); POR_ID.set(a.alerta_id, obj);
  return obj;
}
/* Toda la red el día de la alerta y la mediana de los demás locales de su comunidad (últimos 7 días) */
function contextoRed(r, a) {
  if (!r || !r.puntos.length) return null;
  const com = (REST.get(a.restaurante_id) || {}).com, mediana = xs => { const v = xs.slice().sort((x, y) => x - y), k = v.length >> 1; return v.length ? (v.length % 2 ? v[k] : (v[k - 1] + v[k]) / 2) : null; };
  const vecinos = com && com !== SIN_UBI ? r.locales.filter(l => l.restaurante_id !== a.restaurante_id && (REST.get(l.restaurante_id) || {}).com === com && l.desviacion_pct != null) : [];
  return { red: r.puntos[0].desviacion_pct, com, n: vecinos.length, comunidad: vecinos.length >= 3 ? mediana(vecinos.map(l => l.desviacion_pct)) : null };
}
async function abrirAlertaAPI(a, origen) {
  try { await prepararAPI(a); abrirAlerta(a.alerta_id, origen); } catch (e) { aviso('No se pudo abrir el detalle de esta alerta.', null, 'cerrar'); }
}

/* La serie de la alerta: lo real (línea continua), lo habitual (discontinua), la banda normal (rayada), los días que
   no se evalúan (rombo sobre el eje, con el motivo) y las alertas (triángulo hacia abajo si cae, hacia arriba si sube).
   Nada depende solo del color: cada cosa tiene su forma y su nombre en la leyenda. */
const MET = { ventas: { n: 'Ventas', f: v => eur(v) }, tickets: { n: 'Tickets', f: v => v == null ? '—' : sep(v) + ' tickets' } };
function serieDetalle(host, a, met = 'ventas') {
  const cs = getComputedStyle(host), P = a._puntos, N = P.length, W = Math.max(260, Math.floor((host.clientWidth || 640) - (parseFloat(cs.paddingLeft) || 0) - (parseFloat(cs.paddingRight) || 0))), H = 260, IZ = 52, AB = 34, DE = 10;
  const v = P.map(p => p[met]), e = P.map(p => p[met + '_esperados'] ?? p[met + '_esperadas']), bd = P.map(p => p[met + '_banda']);
  const hi = Math.max(1, ...v.concat(bd.map(b => b && b[1])).filter(x => x != null)) * 1.08;
  const X = i => IZ + i * (W - IZ - DE) / Math.max(1, N - 1), Y = y => 10 + (H - AB - 10) * (1 - y / hi), base = H - AB;
  const tramo = vals => { let d = '', dentro = false; vals.forEach((y, i) => { if (y == null) { dentro = false; return; } d += (dentro ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(y).toFixed(1); dentro = true; }); return d; };
  let banda = '', seg = [];
  const cierra = () => { if (seg.length > 1) banda += 'M' + seg.map(i => X(i).toFixed(1) + ' ' + Y(bd[i][1]).toFixed(1)).join('L') + 'L' + seg.slice().reverse().map(i => X(i).toFixed(1) + ' ' + Y(bd[i][0]).toFixed(1)).join('L') + 'Z'; seg = []; };
  bd.forEach((b, i) => b ? seg.push(i) : cierra()); cierra();
  const paso = Math.pow(10, Math.floor(Math.log10(hi / 3))), st = paso * Math.ceil(hi / 4 / paso);
  let ejes = '';
  for (let y = st; y < hi; y += st) ejes += `<line class="sd-rej" x1="${IZ}" x2="${W - DE}" y1="${Y(y).toFixed(1)}" y2="${Y(y).toFixed(1)}"/><text class="sd-y" x="${IZ - 8}" y="${(Y(y) + 4).toFixed(1)}">${sep(y)}</text>`;
  P.forEach((p, i) => { const d = idxF(p.fecha); if (dt(d).getUTCDate() === 1) ejes += `<text class="sd-x" x="${X(i).toFixed(1)}" y="${H - 8}">${mes(d)}</text>`; });
  let marcas = '';
  P.forEach((p, i) => {
    const x = X(i);
    if (!p.evaluable && p.ventas != null) marcas += `<path class="sd-no" d="M${x.toFixed(1)} ${base + 4}l4 4-4 4-4-4z"/>`;
    if (p.alerta_id && v[i] != null) {
      const y = Y(v[i]), baja = e[i] != null && v[i] < e[i], esta = p.alerta_id === a.alerta_id, k = esta ? 8 : 5.5;
      marcas += `<path class="sd-al${baja ? ' baja' : ' sube'}${esta ? ' esta' : ''}" d="${baja ? `M${(x - k).toFixed(1)} ${(y - k * 1.6).toFixed(1)}h${2 * k}l${-k} ${k * 1.5}z` : `M${(x - k).toFixed(1)} ${(y + k * 1.6).toFixed(1)}h${2 * k}l${-k} ${-k * 1.5}z`}"/>`;
      if (esta) marcas += `<circle class="sd-esta" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="13"/><text class="sd-et" x="${(x > W - DE - 46 ? x - 16 : Math.max(IZ + 40, x)).toFixed(1)}" y="${(baja ? y + 30 : y - 22).toFixed(1)}" text-anchor="${x > W - DE - 46 ? 'end' : 'middle'}">Esta alerta</text>`;
    }
  });
  host.innerHTML = `<svg class="sd-svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${MET[met].n} de ${esc(a.restaurante)} en ${esc(a.canal)} frente a lo habitual">
    <defs><pattern id="sdRaya" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="6" height="6" class="sd-raya-f"/><line x1="0" y1="0" x2="0" y2="6" class="sd-raya"/></pattern></defs>
    ${ejes}<line class="sd-eje" x1="${IZ}" x2="${W - DE}" y1="${base}" y2="${base}"/>
    <path class="sd-banda" d="${banda}"/><path class="sd-esp" d="${tramo(e)}"/><path class="sd-real" d="${tramo(v)}"/>${marcas}
    <line class="sd-guia" y1="10" y2="${base}" visibility="hidden"/></svg>`;
  const svg = $('svg', host), guia = $('.sd-guia', svg);
  host.onpointermove = ev => {
    const bx = svg.getBoundingClientRect(), x = (ev.clientX - bx.left) / bx.width * W, i = Math.max(0, Math.min(N - 1, Math.round((x - IZ) / ((W - IZ - DE) / Math.max(1, N - 1))))), p = P[i];
    guia.setAttribute('visibility', 'visible'); guia.setAttribute('x1', X(i)); guia.setAttribute('x2', X(i));
    const b = bd[i], d = idxF(p.fecha);
    tip.ver(`<b>${cap(DSEM[dt(d).getUTCDay()])} ${fecha(d)}</b><br>${MET[met].n}: ${MET[met].f(v[i])}<br>Lo habitual: ${MET[met].f(e[i])}${b ? `<br>Margen normal: ${MET[met].f(b[0])} – ${MET[met].f(b[1])}` : ''}${!p.evaluable ? `<br><small>No se evalúa: ${esc(p.motivo_exclusion || '')}</small>` : ''}${p.alerta_id ? `<br><b>${p.alerta_id === a.alerta_id ? 'Esta alerta' : 'Otra alerta de este canal'}</b>` : ''}`, ev.clientX, ev.clientY);
  };
  host.onpointerleave = () => { guia.setAttribute('visibility', 'hidden'); tip.fuera(); };
}
const leyendaSerie = met => `<div class="g-ley sd-ley"><span><i class="sl-real"></i>${MET[met].n}</span><span><i class="sl-esp"></i>Lo habitual</span><span><i class="sl-banda"></i>Margen normal</span><span><b class="sl-al" aria-hidden="true">▼▲</b>Alerta: cae o sube</span><span><b class="sl-no" aria-hidden="true">◆</b>No se evalúa (festivo, víspera…)</span></div>`;

/* Comparativa: el mismo día de las semanas anteriores, los otros canales del local ese día y los comparables */
function comparativaHTML(a) {
  const P = a._puntos, k = P.findIndex(p => p.fecha === a._api.fecha), dia = P[k];
  const semanas = [dia, ...[1, 2, 3, 4, 5, 6].map(w => P[k - 7 * w]).filter(Boolean)];
  const max = Math.max(1, ...semanas.map(p => Math.max(p.ventas || 0, p.ventas_esperadas || 0)));
  const dev = p => p.ventas != null && p.ventas_esperadas ? (p.ventas / p.ventas_esperadas - 1) * 100 : null;
  const fila = (p, i) => { const d = idxF(p.fecha), dv = dev(p);
    return `<li class="${i ? '' : 'este'}"><span class="cp-f">${i ? `Hace ${i} ${i === 1 ? 'semana' : 'semanas'}` : 'Este día'}<small>${fecha(d)}${p.alerta_id && i ? ' · con alerta' : ''}</small></span>
      <span class="cp-b" aria-hidden="true"><i style="width:${((p.ventas || 0) / max * 100).toFixed(1)}%"></i><em style="left:${((p.ventas_esperadas || 0) / max * 100).toFixed(1)}%"></em></span>
      <b class="num">${eur(p.ventas)}</b><span class="num cp-d">${dv == null ? '—' : pct(dv)}${p.evaluable ? '' : '<small>no se evalúa</small>'}</span></li>`; };
  const otros = a._otros.length ? a._otros.map(({ canal, p }) => { const dv = dev(p);
    return `<li><span class="cp-f">${esc(canalTxt(canal))}</span><b class="num">${p.ventas == null ? 'sin ventas' : eur(p.ventas)}</b><span class="num cp-d">${dv == null ? '—' : pct(dv)}</span><span class="cp-e${p.alerta_id ? ' al' : ''}">${p.alerta_id ? `${ic('alertas', 12, 2.4)} También con alerta` : `${ic('ok', 12, 2.8)} Sin alerta`}</span></li>`; }).join('')
    : '<li class="cp-vacio">El local no tiene otros canales con ventas.</li>';
  const comp = (a.motivos || []).filter(m => m.regla === 'comparables' || m.regla === 'compartido').map(m => [m.descartado, numEs(m.texto)]);
  const R = a._red, caida = a.desviacion_pct < 0;
  if (R && R.comunidad != null) comp.unshift([Math.abs(R.comunidad) < 5 || (R.comunidad < 0) !== caida, `Los ${R.n} restaurantes de ${R.com} van ${pct(R.comunidad)} frente a lo habitual en los últimos 7 días (mediana)${Math.abs(R.comunidad) < 5 ? ': lo de este local es propio' : (R.comunidad < 0) === caida ? ': parte puede venir de la zona' : ''}.`]);
  if (R && R.red != null) comp.unshift([Math.abs(R.red) < 5, `Toda la red ese día: ${pct(R.red)} frente a lo habitual.`]);
  return `<div class="cp">
    <div class="cp-bloque"><h4>El mismo día de las semanas anteriores</h4><p class="sub">Los ${DSEM[dt(idxF(a._api.fecha)).getUTCDay()]}: la barra es lo vendido y la marca vertical, lo habitual de ese día.</p><ul class="cp-sem">${semanas.map(fila).join('')}</ul></div>
    <div class="cp-bloque"><h4>Los otros canales del local ese día</h4><ul class="cp-can">${otros}</ul></div>
    <div class="cp-bloque"><h4>Los restaurantes comparables</h4><ul class="cp-txt">${comp.length ? comp.map(([ok, t]) => `<li>${ic(ok ? 'ok' : 'ayuda', 14, 2.6)}<span>${esc(t)}</span></li>`).join('') : '<li>Sin dato de restaurantes comparables para este día.</li>'}</ul></div></div>`;
}
/* Por qué no es ruido: cada comprobación, con su resultado en palabras y su icono (no solo color) */
const ORDEN_MOTIVOS = ['calendario', 'apertura', 'cierre', 'reforma', 'compartido', 'pequeno', 'variabilidad', 'comparables'];
/* Un día solo se evalúa si no es apertura, cierre, reforma ni canal pequeño (explicados.py): si hay alerta, esas
   comprobaciones están pasadas aunque la alerta no las traiga escritas. La variación sale de la banda del propio día. */
function motivosCompletos(a) {
  const ya = new Set(a.motivos.map(m => m.regla)), p = (a._puntos || []).find(x => x.fecha === a._api.fecha) || {}, b = p.ventas_banda;
  const implicitos = {
    apertura: 'El local y el canal llevan abiertos lo suficiente para tener con qué comparar.',
    cierre: 'No hay un cierre definitivo cerca de esta fecha.',
    reforma: 'No hubo un cierre largo (obras o reforma) en los días de alrededor.',
    pequeno: 'El canal vende lo suficiente para que un cambio así no sea casualidad.',
    variabilidad: b && p.ventas != null ? `Las ventas (${eur(p.ventas)}) quedan fuera del margen normal de ese día, de ${eur(b[0])} a ${eur(b[1])}.` : null };
  return [...a.motivos, ...Object.entries(implicitos).filter(([k, t]) => t && !ya.has(k)).map(([regla, texto]) => ({ regla, descartado: true, texto }))];
}
function ruidoHTML(a) {
  const motivos = new Map(motivosCompletos(a).map(m => [m.regla, m]));
  const visibles = ORDEN_MOTIVOS.map(k => motivos.get(k)).filter(Boolean);
  const influyen = visibles.filter(m => !m.descartado).map(m => MOTIVO[m.regla] || m.regla);
  const n = visibles.length - influyen.length;
  return `<p class="p-nota">${n} ${n === 1 ? 'factor descartado' : 'factores descartados'}</p>
    ${influyen.length ? `<p class="p-nota"><b>Pueden influir</b> · ${esc(influyen.join(', '))}</p>` : ''}
    <details class="p-ruido"><summary>Ver todas las comprobaciones</summary><ul class="p-checks">${visibles.map(m =>
      `<li class="${m.descartado ? 'ok' : 'ojo'}"><span class="ck-i">${ic(m.descartado ? 'ok' : 'ayuda', 15, 2.8)}</span><span class="ck-t"><b>${MOTIVO[m.regla] || m.regla}</b><small>${m.descartado ? 'Descartado' : 'Puede influir'}</small></span><span class="ck-x">${esc(numEs(m.texto))}</span></li>`).join('')}</ul></details>`;
}

/* ---------------------------------------------------------------- panel de alerta (contenido común)
   Todas las secciones abiertas, con índice para saltar y cabeceras que pliegan. */
const SECCIONES = [['resumen', 'Resumen'], ['grafico', 'Ventas'], ['comparativa', 'Comparativa'], ['plan', 'Qué hacer'], ['ruido', 'Por qué no es ruido'], ['prioridad', 'Prioridad'], ['impacto', 'Impacto'], ['pregunta', 'Pregunta'], ['fuentes', 'Fuentes']];
const seccionesDe = a => SECCIONES.filter(([k]) => k !== 'comparativa' || a._puntos);
const pasosPlan = plan => plan.map((p, i) => `<li data-paso="${p.k}"><span class="pp-n">${i + 1}</span><span><b>${esc(p.t)}</b>${p.d ? `<small>${esc(p.d)}</small>` : ''}</span><span class="pp-ok">${ic('ok', 14, 3)}</span></li>`).join('');
const esDiaria = a => !!a._api || a.comp_urgencia != null || a.tipo_alerta === 'puntual';
const impactoDeUnDia = a => !!a._api || a.t0 === a.t1;
const admiteProyeccion = a => D.sinteticos && a.estado === 'abierta' && !esDiaria(a) && a.impacto_proyectado_4s_eur != null;
function htmlPanel(a) {
  const sc = scoreDe(a), c = colImp(a.impacto_eur), ab = a.estado === 'abierta', plan = planIA(a);
  const proyeccion = admiteProyeccion(a);
  const deUnDia = impactoDeUnDia(a);
  const periodo = deUnDia ? 'Del día' : `Desde el ${fecha(a.t0)}`;
  const tramo = deUnDia ? `del ${fecha(a.t1)}` : `del ${fecha(a.t0)} al ${fecha(a.t1)}`;
  const sec = (id, tit, cuerpo, extra = '') => `<section class="p-sec" id="ps-${id}" data-sec="${id}"><button class="p-cab" aria-expanded="true" aria-controls="pc-${id}"><span>${tit}</span><span class="p-chev">${ic('abajo', 16, 2.2)}</span></button><div class="p-cuerpo" id="pc-${id}"><div class="p-in">${extra ? `<div class="p-herr">${extra}</div>` : ''}${cuerpo}</div></div></section>`;
  return `
  <header class="p-head">
    <div class="p-top">${anillo(sc, 64, 6, null, nivelAlerta(a, sc))}<div class="p-meta">
      <div class="p-chips"><span class="chip">${tipoTxt(a)}</span><span class="chip">${esc(a.canal)}</span>${ab ? `<span class="chip ab">Abierta · ${a.dias} ${a.dias === 1 ? 'día' : 'días'}</span>` : `<span class="chip">Cerrada · ${a.dias} ${a.dias === 1 ? 'día' : 'días'}</span>`}<span class="chip ${a.confianza === 'Alta' ? 'ok' : ''}">${a.confianza === 'Alta' ? ic('ok', 12, 2.8) : ''} Confianza ${String(a.confianza).toLowerCase()}</span></div>
      <h2 class="p-tit">${esc(a.titulo)}</h2>
      <div class="p-lugar">${esc(etiquetaR(a.restaurante_id))}${lugarDetalle(a)}</div></div>
      <button class="p-cerrar" data-cerrar aria-label="Cerrar">${ic('cerrar', 20)}</button></div>
    <nav class="p-indice" aria-label="Secciones de la alerta">${seccionesDe(a).map(([k, n], i) => `<a href="#ps-${k}" data-ir-sec="${k}" class="${i === 0 ? 'on' : ''}">${n}</a>`).join('')}</nav>
  </header>
  <div class="p-scroll">
    ${sec('resumen', 'Resumen', `
      <div class="p-ia"><span class="ia-et">${ic('chispa', 14)} <span data-ia-et>Explicación · cifras comprobadas</span></span><p class="p-expl"></p></div>
      ${a.recomendacion ? `<p class="p-rec">${ic('lupa', 16, 2.4)}<span><b>Qué conviene revisar</b>${esc(a.recomendacion)}</span></p>` : ''}
      <div class="p-hechos${esDiaria(a) ? ' p-hechos-diarios' : ''}">
        <div><small>Impacto en ventas · ${periodo}</small><b class="num" style="color:${c}" data-cuenta="${a.impacto_eur}" data-fmt="eur">${eur(a.impacto_eur)}</b><small>${pct(a.desviacion_pct)} · ${metricaDesviacion(a)}</small></div>
        ${esDiaria(a) ? '' : `<div><small>${proyeccion ? 'Si sigue igual, 4 semanas' : 'Nivel en el episodio'}</small><b class="num">${proyeccion ? eur(a.impacto_proyectado_4s_eur) : pct(a.desviacion_actual_pct)}</b><small>${proyeccion ? 'más a sumar' : 'frente a lo habitual'}</small></div>`}
        <div><small>Palanca</small><b class="num">${pct(a.tickets_pct)}</b><small>tickets · ticket medio ${pct(a.ticket_medio_pct)}</small></div>
        <div><small>Vendido</small><b class="num">${eurK(a.real_eur).replace('+', '')}</b><small>habitual ${eurK(a.esperado_eur).replace('+', '')}</small></div>
      </div>`)}
    ${a._puntos ? sec('grafico', 'Ventas y tickets frente a lo habitual', `<div class="sd-host" data-graf></div><div data-ley>${leyendaSerie('ventas')}</div>`,
      `<span class="p-seg" role="group" aria-label="Qué se muestra"><button data-met="ventas" class="on">Ventas</button><button data-met="tickets">Tickets</button></span>`)
      + sec('comparativa', 'Comparativa', comparativaHTML(a))
    : sec('grafico', 'Ventas frente a lo habitual', `<div class="g-host" data-graf></div>
      <div class="g-ley"><span><i class="l-real"></i>Ventas</span><span><i class="l-esp"></i>Lo habitual</span><span><i class="l-banda"></i>Margen normal</span><span><i class="l-zona" style="background:${c}"></i>En alerta</span></div>`,
      `<span class="p-seg" role="group" aria-label="Detalle del gráfico"><button data-modo="semanal" class="on">Semanal</button><button data-modo="diario">Diario</button></span>`)}
    ${sec('plan', 'Qué hacer', `
      <div class="p-acciones">${planEnBandeja(a) ? `<button class="btn" data-ir-tareas>${ic('ok', 15, 2.6)} Plan en tu bandeja · ver tareas</button>` : `<button class="btn pri" data-acc="plan">${ic('chispa', 15)} Aceptar el plan de la IA</button>`}
        <div class="menu"><button class="btn" data-menu aria-haspopup="true" aria-expanded="false">Otras acciones ${ic('abajo', 14, 2.4)}</button>
          <div class="menu-lista" role="menu"><button role="menuitem" data-acc="asignar">Asignar a ${esc(a.zona === SIN_UBI ? 'operaciones' : a.zona)}</button><button role="menuitem" data-acc="correo">Redactar correo al gerente</button><button role="menuitem" data-acc="tarea">Crear tarea suelta</button><button role="menuitem" data-acc="posponer">Posponer 7 días</button><button role="menuitem" data-acc="explicada">Tenía explicación</button></div></div></div>
      <ol class="p-plan">${pasosPlan(plan)}</ol>
      <form class="p-pide" data-replan><label class="oculto" for="rp-${a.alerta_id}">Indicación para la IA</label><input id="rp-${a.alerta_id}" autocomplete="off" maxlength="300" placeholder="Pide un cambio: «el gerente está de vacaciones»…"><button class="btn" type="submit">${ic('chispa', 14)} Rehacer el plan</button></form>`)}
    ${sec('ruido', 'Por qué no es ruido', a._puntos && a.motivos.length ? ruidoHTML(a) : `<ul class="p-lista">${contexto(a).map(([k, v]) => `<li><span>${k}</span><span>${esc(v)}</span></li>`).join('')}</ul><p class="p-nota">${esc(a.confianza_motivo || '')}</p>`)}
    ${sec('prioridad', 'Por qué tiene esta prioridad', `${a._puntos ? `<p class="p-eur"><span>Euros en juego ese día</span><b class="num ${a.impacto_eur < 0 ? 'baja-tx' : 'sube-tx'}">${eur(a.impacto_eur, true)}</b><small>${eur(a.real_eur)} vendidos frente a ${eur(a.esperado_eur)} habituales</small></p>` : ''}<div data-desglose></div>
      ${a._api ? '' : `<details class="p-pesos"><summary>Ajustar los pesos</summary><div class="pesos">${[['wi', 'Euros en juego'], ['ws', 'Severidad'], ['wp', a.comp_urgencia == null ? 'Duración' : 'Urgencia']].map(([k, n]) => `<label><span>${n}<b class="num" data-vw="${k}">${E.w[k]}</b></span><input type="range" min="0" max="100" value="${E.w[k]}" data-w="${k}"></label>`).join('')}</div></details>`}`)}
    ${sec('impacto', 'Impacto', deUnDia ? `<p class="p-eur"><span>Diferencia en ventas ${tramo}</span><b class="num" style="color:${c}">${eur(a.impacto_eur, true)}</b><small>${eur(a.real_eur)} vendidos frente a ${eur(a.esperado_eur)} habituales</small></p>`
      : `<div class="p-dos"><div><small class="et">${a.impacto_eur < 0 ? 'Lo que se ha dejado de vender' : 'Lo que se ha vendido de más'}</small><div data-acum></div><div class="p-acum-pie"></div></div>
      ${proyeccion ? `<div class="p-sim${a.impacto_eur > 0 ? ' pos' : ''}"><small class="et">${a.impacto_eur > 0 ? '¿Cuánto suma si se mantiene?' : '¿Cuánto cuesta esperar?'}</small><p>${a.impacto_eur > 0 ? 'Si sigue así durante' : 'Si se corrige dentro de'} <b class="num" data-sim-n>4 semanas</b></p><input type="range" min="1" max="12" value="4" data-sim aria-label="Semanas"><b class="p-sim-v num" data-sim-v></b><small data-sim-d></small></div>`
        : D.sinteticos && !esDiaria(a) && !ab ? `<div class="p-sim"><small class="et">Cómo terminó</small><p>Duró ${a.dias} días y se cerró el ${fecha(a.t1, true)}. Vigía avisó ${a.td - a.t0} días después de empezar.</p></div>`
        : D.sinteticos ? '' : '<p class="p-nota">Los importes están escalados por restaurante. Para comparar locales, consulta también la desviación porcentual.</p>'}</div>`)}
    ${sec('pregunta', 'Pregunta sobre esta alerta', `<div class="p-sug">${['¿Por qué puede ser?', '¿Ha pasado antes aquí?', 'Redacta un correo al gerente'].map(x => `<button class="chip-b" data-pq="${esc(x)}">${esc(x)}</button>`).join('')}</div>
      <form class="p-pide" data-pqf><label class="oculto" for="pq-${a.alerta_id}">Tu pregunta</label><input id="pq-${a.alerta_id}" autocomplete="off" maxlength="400" placeholder="O escribe tu pregunta sobre esta alerta…"><button class="btn" type="submit">${ic('enviar', 14)} Preguntar</button></form><div class="p-resp"></div>`)}
    ${sec('fuentes', 'De dónde sale cada cifra', `<div class="p-fuentes"><p><b>Diferencia.</b> Ventas reales menos habituales ${tramo}: ${eur(a.real_eur)} frente a ${eur(a.esperado_eur)}.</p><p><b>Palanca.</b> Ventas = tickets × ticket medio en el mismo periodo.</p>${proyeccion ? '<p><b>Proyección.</b> Desviación actual aplicada a lo habitual de las próximas 4 semanas.</p>' : ''}<p><b>Detección.</b> Comparación con lo habitual para ese restaurante y canal.</p></div>`)}
    <div class="p-valor"><b>¿Te ha servido?</b>${[['real', 'Sí, era real'], ['explicada', 'Tenía explicación'], ['falsa', 'Falsa alarma']].map(([k, n]) => `<button class="chip-b ${E.valor[a.alerta_id] === k ? 'on' : ''}" data-val="${k}">${n}</button>`).join('')}</div>
  </div>`;
}
function desglose(host, a) {
  const { wi, ws, wp } = E.w, tt = wi + ws + wp || 1, sc = scoreDe(a);
  const ci = wi * a.comp_impacto / tt, cs = ws * a.severidad / tt, cp = wp * a.persistencia / tt, s = ci + cs + cp || 1;
  const diaria = a._api || a.comp_urgencia != null;
  const dg = a._api?.desglose_prioridad;
  const total = `<li><span><b>Total</b></span><b class="num">${sc} de 100 · prioridad ${nivelAlerta(a, sc)}</b></li>`;
  if (a._api && !dg) { host.innerHTML = `<ul class="p-lista">${total}</ul>`; return; }
  const p = dg ? [dg.impacto ?? dg.euros, dg.rareza, dg.urgencia].map(v => v ?? 0)
    : diaria ? componentesPrioridad(a) : [ci / s * sc, cs / s * sc, cp / s * sc];
  const pl = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;
  const partesU = diaria ? [a.racha_dias != null && pl(a.racha_dias, 'día seguido en este canal', 'días seguidos en este canal'),
    a.canales_dia != null && pl(a.canales_dia, 'canal con alerta ese día', 'canales con alerta ese día'),
    a.repeticiones_recientes != null && D.prioridad_diaria && pl(a.repeticiones_recientes, `episodio previo del mismo tipo en ${D.prioridad_diaria.ventana} días`, `episodios previos del mismo tipo en ${D.prioridad_diaria.ventana} días`)].filter(Boolean) : [];
  const urgencia = diaria ? `<p class="p-nota">Urgencia ${esc(String(a.urgencia || '').toLowerCase())} el ${fecha(a.t1)}${partesU.length ? '. ' + partesU.join(' · ') : ''}.</p>` : '';
  host.innerHTML = `<div class="dg-barra"><i style="width:${p[0].toFixed(1)}%;background:var(--d1)"></i><i style="width:${p[1].toFixed(1)}%;background:var(--d2)"></i><i style="width:${p[2].toFixed(1)}%;background:var(--d3)"></i></div>
    <ul class="p-lista"><li><span><i class="dg-c" style="background:var(--d1)"></i>Euros en juego${diaria ? ' ese día' : ''}${a._api ? '' : ` · peso ${wi}`}</span><b class="num">+${p[0].toFixed(1)}</b></li><li><span><i class="dg-c" style="background:var(--d2)"></i>Severidad${a._api ? '' : ` · peso ${ws}`}</span><b class="num">+${p[1].toFixed(1)}</b></li><li><span><i class="dg-c" style="background:var(--d3)"></i>${diaria ? 'Urgencia' : 'Duración'}${a._api ? '' : ` · peso ${wp}`}</span><b class="num">+${p[2].toFixed(1)}</b></li>${total}</ul>${urgencia}`;
}
/* Conecta el panel: escritura de la IA, gráfico, índice con scrollspy, plegado, acciones */
function activarPanel(root, a, cb = {}) {
  const p = $('.p-expl', root), texto = a.explicacion || '';
  if (MOV && !E.escritas.has(a.alerta_id)) {
    E.escritas.add(a.alerta_id); p.classList.add('escribe'); let i = 0; const paso = Math.max(3, Math.round(texto.length / 50));
    const tick = () => { if (p.dataset.origen) return; i = Math.min(texto.length, i + paso); p.textContent = texto.slice(0, i); if (i < texto.length && p.isConnected) requestAnimationFrame(tick); else p.classList.remove('escribe'); };
    setTimeout(() => requestAnimationFrame(tick), 250);
  } else p.textContent = texto;
  SRV.listo.then(() => {
    if (!SRV.ia || a._api) return;       /* las alertas de la API ya traen su explicación (contrato: sin /api/explicar) */
    api('/api/explicar', { alerta_id: a.alerta_id }).then(r => {
      if (r.origen !== 'ia' || !p.isConnected) return;
      p.dataset.origen = 'ia'; p.classList.remove('escribe'); p.textContent = r.texto;
      const et = $('[data-ia-et]', root); if (et) et.textContent = 'Explicación de la IA · cifras comprobadas';
    }).catch(() => { });
  });
  let modo = modoInicial(a), met = 'ventas';
  $$('[data-modo]', root).forEach(x => x.classList.toggle('on', x.dataset.modo === modo));
  const pintarG = () => a._puntos ? serieDetalle($('[data-graf]', root), a, met) : area($('[data-graf]', root), a, { modo, H: 240 });
  $$('[data-met]', root).forEach(b => b.onclick = ev => { ev.stopPropagation(); met = b.dataset.met; $$('[data-met]', root).forEach(x => x.classList.toggle('on', x === b)); $('[data-ley]', root).innerHTML = leyendaSerie(met); pintarG(); });
  requestAnimationFrame(pintarG);
  $$('[data-modo]', root).forEach(b => b.onclick = ev => { ev.stopPropagation(); modo = b.dataset.modo; $$('[data-modo]', root).forEach(x => x.classList.toggle('on', x === b)); pintarG(); });
  const acc = () => { const r = acumulado($('[data-acum]', root), a); $('.p-acum-pie', root).innerHTML = `<span>Hasta ${a.estado === 'abierta' ? 'hoy' : 'el cierre'}: <b class="num">${eur(r.c)}</b></span>${r.proy ? `<span>en 4 semanas: <b class="num">${eur(r.fin)}</b></span>` : ''}`; };
  if ($('[data-acum]', root)) requestAnimationFrame(acc);
  desglose($('[data-desglose]', root), a);
  contar(root);
  $$('[data-w]', root).forEach(r => r.oninput = () => { E.w[r.dataset.w] = +r.value; $(`[data-vw="${r.dataset.w}"]`, root).textContent = r.value; desglose($('[data-desglose]', root), a); cb.alPesos && cb.alPesos(); });
  const sim = $('[data-sim]', root);
  if (sim) { const rit = (a.impacto_proyectado_4s_eur || 0) / 4; const f = () => { const n = +sim.value; $('[data-sim-n]', root).textContent = n + (n === 1 ? ' semana' : ' semanas'); $('[data-sim-v]', root).textContent = eur(a.impacto_eur + rit * n, true); $('[data-sim-d]', root).textContent = a.impacto_eur > 0 ? `${eur(a.impacto_eur, true)} hasta hoy y ${eur(rit * n, true)} más si sigue así` : `${eur(a.impacto_eur)} hasta hoy y ${eur(rit * n)} más si sigue igual`; }; sim.oninput = f; f(); }
  // plegado de secciones
  $$('.p-cab', root).forEach(b => b.onclick = ev => { if (ev.target.closest('.p-seg')) return; const s = b.closest('.p-sec'), abierto = s.classList.toggle('plegada'); b.setAttribute('aria-expanded', !abierto); });
  // índice + scrollspy
  const sc = $('.p-scroll', root);
  $$('[data-ir-sec]', root).forEach(x => x.onclick = ev => { ev.preventDefault(); const s = $('#ps-' + x.dataset.irSec, root); s.classList.remove('plegada'); sc.scrollTo({ top: s.offsetTop - 8, behavior: MOV ? 'smooth' : 'auto' }); });
  const spy = () => { let act = SECCIONES[0][0]; $$('.p-sec', root).forEach(s => { if (s.offsetTop - sc.scrollTop < 120) act = s.dataset.sec; }); $$('[data-ir-sec]', root).forEach(x => x.classList.toggle('on', x.dataset.irSec === act)); };
  sc.addEventListener('scroll', spy, { passive: true });
  // menú de acciones
  const mb = $('[data-menu]', root), ml = $('.menu-lista', root);
  mb.onclick = ev => { ev.stopPropagation(); const on = !ml.classList.contains('on'); ml.classList.toggle('on', on); mb.setAttribute('aria-expanded', on); };
  root.addEventListener('click', ev => { if (!ev.target.closest('.menu')) { ml.classList.remove('on'); mb.setAttribute('aria-expanded', 'false'); } });
  $$('[data-acc]', root).forEach(b => b.onclick = () => { ml.classList.remove('on'); accion(b.dataset.acc, a, root, cb); });
  const irT = $('[data-ir-tareas]', root); if (irT) irT.onclick = () => { cb.cerrar && cb.cerrar(); if (location.hash !== '#tareas') location.hash = 'tareas'; };
  $$('[data-val]', root).forEach(b => b.onclick = () => {
    E.valor[a.alerta_id] = b.dataset.val; $$('[data-val]', root).forEach(x => x.classList.toggle('on', x === b)); sonido();
    if (!SRV.on) return aviso('Gracias: Vigía usará tu valoración para afinar.');
    guardarValor(a, b.dataset.val).then(ok => ok ? aviso('Valoración guardada. Gracias: servirá para afinar Vigía.') : aviso('No se pudo guardar la valoración en el servidor.', null, 'cerrar'));
  });
  const preguntaP = async (q, libre) => { const box = $('.p-resp', root); box.innerHTML = `<div class="p-burbuja"><span class="puntos-esc"><i></i><i></i><i></i></span></div>`; const [R] = await Promise.all([(libre && !SRV.ia ? Promise.resolve({ txt: `Para responder preguntas libres hace falta la IA conectada (vigia servir con una clave configurada). Mientras, esto es lo que Vigía sabe de esta alerta:\n\n${a.explicacion}`, cards: [] }) : responderIA(q, a)), esperar(MOV ? 450 : 0)]); { box.innerHTML = `<div class="p-burbuja"><p style="white-space:pre-line;margin:0">${esc(R.txt)}</p>${R.cards.length ? `<div class="p-cards">${R.cards.map(x => `<button class="chip-b" data-abrir="${x.alerta_id}">${esc(x.restaurante)} · ${esc(x.canal)} · ${eurK(x.impacto_eur)}</button>`).join('')}</div>` : ''}${R.copiar ? `<button class="chip-b" data-copiar>${ic('copiar', 13)} Copiar</button>` : ''}<span class="bm-pie">${ic('ok', 11, 3)} ${pieRespuesta(R)}</span></div>`; box.dataset.origen = R.ia ? 'ia' : 'navegador'; $$('[data-abrir]', box).forEach(x => x.onclick = () => abrirTarjeta(R.cards.find(c => c.alerta_id === x.dataset.abrir), x)); const cp = $('[data-copiar]', box); if (cp) cp.onclick = async () => { try { await navigator.clipboard.writeText(tr(R.copiar)); aviso('Copiado.'); } catch (e) { aviso('No se pudo copiar desde aquí.', null, 'cerrar'); } }; } };
  $$('[data-pq]', root).forEach(b => b.onclick = () => preguntaP(b.dataset.pq));
  const fq = $('[data-pqf]', root); if (fq) fq.onsubmit = ev => { ev.preventDefault(); const q = $('input', fq).value.trim(); if (q) preguntaP(q, true); };
  const fr = $('[data-replan]', root);
  if (fr) fr.onsubmit = async ev => {
    ev.preventDefault(); const inp = $('input', fr), txt = inp.value.trim(); if (!txt) return;
    const ol = $('.p-plan', root), antes = E.planes[a.alerta_id], btn = $('button', fr); btn.disabled = true; ol.classList.add('pensando');
    const [R] = await Promise.all([replanear(a, txt), esperar(MOV ? 450 : 0)]);
    E.planes[a.alerta_id] = R.pasos; ol.innerHTML = pasosPlan(R.pasos); ol.classList.remove('pensando'); btn.disabled = false; inp.value = '';
    aviso(R.ia ? 'Plan rehecho por la IA con tu indicación.' : 'Indicación añadida al plan.', () => { if (antes) E.planes[a.alerta_id] = antes; else delete E.planes[a.alerta_id]; ol.innerHTML = pasosPlan(planIA(a)); });
  };
  $$('[data-cerrar]', root).forEach(b => b.onclick = () => cb.cerrar && cb.cerrar());
}
function accion(k, a, root, cb = {}) {
  /* lo que ya está en la bandeja no se duplica (al abrir la alerta desde una tarea se podía volver a aceptar) */
  if ((k === 'plan' || k === 'asignar') && planEnBandeja(a)) return aviso('Este plan ya está en tu bandeja de tareas.');
  if (k === 'tarea' && E.tareas.some(t => t.alerta === a.alerta_id && t.txt === a.recomendacion.replace(/\.$/, ''))) return aviso('Esa tarea ya está en tu bandeja.');
  if (k === 'plan') {
    const pasos = $$('.p-plan li', root);
    pasos.forEach((li, i) => setTimeout(() => li.classList.add('hecho'), MOV ? i * 220 : 0));
    planIA(a).forEach((p, i) => nuevaTarea(a, p.t, i === 0 ? 'hecho' : 'pend'));
    E.hechas.add(a.alerta_id); sonido();
    setTimeout(() => { aviso(`Plan aceptado: 3 tareas en la bandeja de ${a.zona}.`, () => { E.tareas = E.tareas.filter(t => t.alerta !== a.alerta_id); E.hechas.delete(a.alerta_id); pasos.forEach(li => li.classList.remove('hecho')); cb.alCambiar && cb.alCambiar(); }); cb.alCambiar && cb.alCambiar(); }, MOV ? 700 : 0);
  } else if (k === 'asignar') { nuevaTarea(a, `Asignada a la zona ${a.zona}`, 'hecho'); E.hechas.add(a.alerta_id); sonido(); aviso(`Asignada a la responsable de la zona ${a.zona}.`, () => { E.hechas.delete(a.alerta_id); cb.alCambiar && cb.alCambiar(); }); cb.alCambiar && cb.alCambiar(); }
  else if (k === 'correo') { const pr = $('[data-pq="Redacta un correo al gerente"]', root); $('#ps-pregunta', root).classList.remove('plegada'); pr && pr.click(); $('.p-scroll', root).scrollTo({ top: $('#ps-pregunta', root).offsetTop - 8, behavior: MOV ? 'smooth' : 'auto' }); }
  else if (k === 'tarea') { nuevaTarea(a, a.recomendacion.replace(/\.$/, '')); aviso('Tarea creada en la bandeja.'); sonido(); cb.alCambiar && cb.alCambiar(); }
  else if (k === 'posponer') { aviso('Pospuesta 7 días: volverá a aparecer el ' + fecha(D.hoy + 7) + '.', null, 'reloj'); }
  else if (k === 'explicada') { E.valor[a.alerta_id] = 'explicada'; $$('[data-val]', root).forEach(x => x.classList.toggle('on', x.dataset.val === 'explicada')); guardarValor(a, 'explicada'); aviso('Marcada como explicada.'); }
}

/* Una alerta de uno o pocos días se ve mejor día a día: la media semanal esconde el pico */
const modoInicial = a => a.dias <= 3 ? 'diario' : 'semanal';
/* ---------- panel de detalle: cada estilo lo coloca y anima a su manera (o.antes / o.despues) */
const PANEL = { abrir: null, cerrar: null };
function abrirAlerta(id, origen) {
  const a = POR_ID.get(id); if (!a) return; E.sel = id;
  const lat = $('#lateral');
  const llenar = () => {
    PANEL.antes && PANEL.antes(a, origen);
    lat.innerHTML = `<div class="panel">${htmlPanel(a)}</div>`;
    lat.classList.add('on'); $('#velo')?.classList.add('on'); document.body.classList.add('con-detalle');
    activarPanel(lat, a, { cerrar: cerrarAlerta, abrir: x => abrirAlerta(x), alPesos: () => K.alPesos(), alCambiar: () => K.alCambiar('panel') });
    PANEL.abrir && PANEL.abrir(a, origen);
  };
  if (origen && MOV && document.startViewTransition && !PANEL.sinMorph) {
    origen.style.viewTransitionName = 'morph';
    const t = document.startViewTransition(() => { origen.style.viewTransitionName = ''; lat.style.transition = 'none'; lat.style.viewTransitionName = 'morph'; llenar(); });
    t.finished.finally(() => { lat.style.viewTransitionName = ''; lat.style.transition = ''; });
  } else llenar();
}
function cerrarAlerta() {
  const lat = $('#lateral'); if (!lat.classList.contains('on')) return;
  lat.classList.remove('on'); $('#velo')?.classList.remove('on'); document.body.classList.remove('con-detalle');
  const o = E.sel && $(`[data-id="${E.sel}"]`); E.sel = null; PANEL.cerrar && PANEL.cerrar(); o?.focus({ preventScroll: true });
}

/* ---------- detalle de la alerta: índice lateral numerado y cada apartado en su tarjeta, con número y para qué sirve */
const DESC_SEC = { resumen: 'Qué pasa, en una frase y cuatro cifras', grafico: 'Ventas y tickets frente a lo habitual', comparativa: 'Otras semanas, otros canales y comparables', plan: 'El plan de la IA, en tres pasos', ruido: 'Las pruebas de que es real', prioridad: 'De dónde sale su número', impacto: 'Lo perdido y lo que cuesta esperar', impactoPos: 'Lo vendido de más y cuánto suma si dura', pregunta: 'Pregunta a la IA sobre este caso', fuentes: 'Cómo se calcula cada cifra' };
function descSec(k) {
  const a = POR_ID.get(E.sel);
  if (k === 'resumen') return 'Qué pasó y qué conviene revisar';
  if (k !== 'impacto' || !a) return DESC_SEC[k] || '';
  if (!admiteProyeccion(a)) return impactoDeUnDia(a) ? 'Diferencia del día frente a lo habitual' : 'Diferencia acumulada frente a lo habitual';
  return a.impacto_eur > 0 ? DESC_SEC.impactoPos : DESC_SEC.impacto;
}
PANEL.abrir = () => {
  const pan = $('#lateral .panel'); if (!pan || $('.p-marco', pan)) return;
  const ind = $('.p-indice', pan), sc = $('.p-scroll', pan);
  $$('a', ind).forEach((x, i) => { const k = x.dataset.irSec; x.innerHTML = `<span class="pi-n">${i + 1}</span><span class="pi-t"><b>${esc(x.textContent)}</b><small>${descSec(k)}</small></span>`; });
  $$('.p-sec', sc).forEach((sec, i) => { const cab = $('.p-cab', sec), t = cab.firstElementChild; t.className = 'pc-t'; t.innerHTML = `<b>${esc(t.textContent)}</b><small>${descSec(sec.dataset.sec)}</small>`; cab.insertAdjacentHTML('afterbegin', `<span class="pc-n" aria-hidden="true">${i + 1}</span>`); });
  const marco = document.createElement('div'); marco.className = 'p-marco'; const lado = document.createElement('aside'); lado.className = 'p-lado'; lado.setAttribute('aria-label', 'Apartados');
  lado.append(ind); lado.insertAdjacentHTML('beforeend', `<div class="p-plegar"><button type="button" data-todo="1">Plegar todo</button><button type="button" data-todo="0">Desplegar todo</button></div>`);
  sc.before(marco); marco.append(lado, sc);
  $$('[data-todo]', lado).forEach(b => b.onclick = () => { const plegar = b.dataset.todo === '1'; $$('.p-sec', sc).forEach(x => { x.classList.toggle('plegada', plegar); $('.p-cab', x).setAttribute('aria-expanded', !plegar); }); if (!plegar) sc.scrollTo({ top: 0 }); });
  let pend = false; sc.addEventListener('scroll', () => { if (pend) return; pend = true; requestAnimationFrame(() => { ind.style.setProperty('--prog', (sc.scrollTop / Math.max(1, sc.scrollHeight - sc.clientHeight)).toFixed(3)); pend = false; }); }, { passive: true });
};
