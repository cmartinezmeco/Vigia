(() => {
'use strict';
const D = window.__VIGIA__;
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
if (!D) { $('#vista').innerHTML = '<div class="vacio"><b>No hay datos cargados</b>Ejecuta el análisis para generar esta página.</div>'; return; }

/* ------------------------------------------------------------------ utilidades */
const DIA = 864e5, F0 = Date.parse(D.f0 + 'T00:00:00Z'), N = D.n_dias, HOY = N - 1;
const MES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
const DSEM = ['domingo', 'lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado'];
const PAIS = { ES: 'España', PT: 'Portugal', IT: 'Italia' };
const dia = i => new Date(F0 + i * DIA);
const fCorta = i => { const d = dia(i); return d.getUTCDate() + ' ' + MES[d.getUTCMonth()]; };
const fLarga = i => { const d = dia(i); return d.getUTCDate() + ' ' + MES[d.getUTCMonth()] + ' ' + d.getUTCFullYear(); };
const nf = new Intl.NumberFormat('es-ES', { maximumFractionDigits: 0, useGrouping: 'always' });
const eur = v => v == null ? 'sin dato' : (v < 0 ? '−' : '') + nf.format(Math.abs(Math.round(v))) + ' €';
const eurS = v => v == null ? 'sin dato' : (v < 0 ? '−' : '+') + nf.format(Math.abs(Math.round(v))) + ' €';
const pct = (v, dec = 1) => v == null ? 'sin dato' : (v < 0 ? '−' : '+') + Math.abs(v).toFixed(dec).replace('.', ',') + ' %';
const pctAbs = v => Math.abs(v).toFixed(1).replace('.', ',') + ' %';
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const norm = s => String(s ?? '').toLowerCase().normalize('NFKD').replace(/[̀-ͯ]/g, '');
const plural = (n, uno, varios) => n + ' ' + (n === 1 ? uno : varios);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

const AL = D.alertas, POR_ID = new Map(AL.map(a => [a.alerta_id, a]));
const PRINC = AL.filter(a => !a.agrupada_en);
const HIJOS = new Map();
AL.forEach(a => { if (a.agrupada_en) (HIJOS.get(a.agrupada_en) || HIJOS.set(a.agrupada_en, []).get(a.agrupada_en)).push(a); });
const REST = new Map(D.restaurantes.map(r => [r.id, r]));
const ABIERTAS = PRINC.filter(a => a.estado === 'abierta');

const U = D.umbrales, PESO0 = { i: U.peso_impacto, s: U.peso_severidad, p: U.peso_persistencia };
AL.forEach(a => {
  a.score0 = a.score; a.prioridad0 = a.prioridad;
  const b = 100 * Math.pow(a.comp_impacto || 1e-6, PESO0.i) * Math.pow(a.severidad || 1e-6, PESO0.s) * Math.pow(a.persistencia || 1e-6, PESO0.p);
  a.aj = b > 0 ? a.score / b : 1;
});
function aplicarPesos(w) {
  const t = (w.i + w.s + w.p) || 1, n = { i: w.i / t, s: w.s / t, p: w.p / t };
  const igual = ['i', 's', 'p'].every(k => Math.abs(n[k] - PESO0[k]) < 0.006);
  AL.forEach(a => {
    a.score = igual ? a.score0 : clamp(100 * Math.pow(a.comp_impacto || 1e-6, n.i) * Math.pow(a.severidad || 1e-6, n.s) * Math.pow(a.persistencia || 1e-6, n.p) * a.aj, 0, 100);
    a.prioridad = igual ? a.prioridad0 : a.score >= U.umbral_alta ? 'Alta' : a.score >= U.umbral_media ? 'Media' : 'Baja';
  });
  PRINC.sort((a, b) => b.score - a.score);
  return igual;
}
const media4 = id => { const v = (D.matriz[id] || []).slice(-4).filter(x => x != null); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null; };
const guardado = (k, def) => { try { return JSON.parse(localStorage.getItem(k)) ?? def; } catch { return def; } };
const guardar = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* sin almacenamiento: no pasa nada */ } };
const VAL = guardado('vigia-valoraciones', {});
const VAL_TXT = { util: 'Útil', ruido: 'No era nada', conocida: 'Ya lo sabíamos' };

const E = { vista: 'hoy', alerta: null, rest: null, servidor: false, ia: false, modelo: '', chat: [],
  f: { periodo: 90, prioridad: '', tipo: '', dir: '', marca: '', pais: '', canal: '', abiertas: false, sinRevisar: false },
  rango: 'episodio', rangoR: 180, red: { semanas: Math.min(52, D.n_sem), grupo: 'pais', orden: 'desv', modo: 'matriz' },
  pesos: guardado('vigia-pesos', null) || { ...PESO0 }, verPesos: false };
aplicarPesos(E.pesos);

/* ------------------------------------------------------------------ piezas pequeñas */
const ICONO = {
  hoy: '<path d="M10 3v2M10 15v2M3 10h2M15 10h2M5.2 5.2l1.4 1.4M13.4 13.4l1.4 1.4M14.8 5.2l-1.4 1.4M6.6 13.4l-1.4 1.4" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/><circle cx="10" cy="10" r="3" fill="none" stroke="currentColor" stroke-width="1.6"/>',
  alertas: '<path d="M5 8a5 5 0 0 1 10 0c0 4 1.5 5 1.5 5h-13S5 12 5 8zM8.3 16a1.8 1.8 0 0 0 3.4 0" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>',
  red: '<path d="M3.5 4.5h3v3h-3zM8.5 4.5h3v3h-3zM13.5 4.5h3v3h-3zM3.5 9.5h3v3h-3zM8.5 9.5h3v3h-3zM13.5 9.5h3v3h-3zM3.5 14.5h3v1h-3zM8.5 14.5h3v1h-3zM13.5 14.5h3v1h-3z" fill="currentColor"/>',
  informe: '<path d="M5.5 3.5h6l3 3v10h-9zM11.5 3.5v3h3M7.5 10h5M7.5 13h5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round"/>',
  metodo: '<path d="M4 15.5V9M8 15.5V5M12 15.5v-4M16 15.5V7" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
};
const svgI = (k, t = 18) => `<svg viewBox="0 0 20 20" width="${t}" height="${t}" aria-hidden="true">${ICONO[k]}</svg>`;
const prio = a => `<span class="prio ${a.prioridad}" title="Prioridad ${a.prioridad.toLowerCase()}"><i></i><i></i><i></i></span>`;
const flecha = neg => `<svg viewBox="0 0 10 10" width="9" height="9" aria-hidden="true"><path d="${neg ? 'M5 9 1 2h8z' : 'M5 1 9 8H1z'}" fill="currentColor"/></svg>`;
const delta = (v, txt) => `<span class="delta ${v < 0 ? 'neg' : 'pos'}">${flecha(v < 0)}${txt}</span>`;
const seg = (id, ops, valor) => `<div class="seg" role="group" data-seg="${id}">${ops.map(([v, t]) => `<button type="button" data-v="${v}" aria-pressed="${String(v) === String(valor)}">${t}</button>`).join('')}</div>`;
const duracion = a => a.estado === 'abierta' ? `abierta, ${plural(a.dias, 'día', 'días')}` : plural(a.dias, 'día', 'días');

const tip = $('#tip');
function verTip(html, x, y) {
  tip.innerHTML = html; tip.hidden = false;
  const r = tip.getBoundingClientRect();
  tip.style.left = clamp(x + 14 + r.width > innerWidth ? x - r.width - 12 : x + 14, 6, innerWidth - r.width - 6) + 'px';
  tip.style.top = clamp(y + 16 + r.height > innerHeight ? y - r.height - 10 : y + 16, 6, innerHeight - r.height - 6) + 'px';
}
const sinTip = () => { tip.hidden = true; };

/* ------------------------------------------------------------------ series */
function serieDe(a) {
  if (a.serie) return { r: a.serie.r, e: a.serie.e, off: a.serie.i0, s: () => 0.03, cal: null };
  const S = D.series[a.k], e = S.e.slice();
  if (a.eo) a.eo.forEach((v, i) => { const t = a.t0 + i; if (t >= 0 && t < e.length) e[t] = v; });
  return { r: S.r, e, off: 0, s: i => S.s[Math.min(S.s.length - 1, Math.floor(i / 7))] ?? 0.06, cal: D.calendario[a.pais + '|' + a.marca] };
}
function serieClave(k, rest) {
  const S = D.series[k];
  return { r: S.r, e: S.e, off: 0, s: i => S.s[Math.min(S.s.length - 1, Math.floor(i / 7))] ?? 0.06, cal: D.calendario[rest.pais + '|' + rest.marca] };
}
function desvVentana(k, i0, i1) {
  const S = D.series[k]; if (!S) return null;
  let r = 0, e = 0;
  for (let i = Math.max(0, i0); i <= Math.min(N - 1, i1); i++) if (S.r[i] != null && S.e[i] != null) { r += S.r[i]; e += S.e[i]; }
  return e > 0 ? (r / e - 1) * 100 : null;
}
const camino = (arr, off, ini, fin, X, Y) => {
  let d = '', pluma = false;
  for (let i = ini; i <= fin; i++) { const v = arr[i - off]; if (v == null) { pluma = false; continue; } d += (pluma ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(v).toFixed(1); pluma = true; }
  return d;
};

/* Gráfico principal: real frente a lo habitual, margen normal, periodos en alerta y calendario */
function grafico(host, o) {
  const W = Math.max(420, Math.round(host.clientWidth || 880)), H = o.alto || (W < 560 ? 250 : 310), m = { l: 52, r: 12, t: 12, b: 46 };
  const ini = Math.max(o.ini, o.off, 0), fin = Math.min(o.fin, o.off + o.r.length - 1);
  const n = fin - ini + 1;
  if (n < 3) { host.innerHTML = '<div class="vacio">No hay días suficientes para dibujar esta serie.</div>'; return; }
  const R = i => o.r[i - o.off], Eh = i => o.e[i - o.off];
  const lo = [], hi = []; let mn = Infinity, mx = -Infinity;
  for (let i = ini; i <= fin; i++) {
    const e = Eh(i), s = o.s(i), r = R(i);
    lo.push(e == null ? null : e * Math.exp(-2.5 * s)); hi.push(e == null ? null : e * Math.exp(2.5 * s));
    [r, lo.at(-1), hi.at(-1)].forEach(v => { if (v != null) { mn = Math.min(mn, v); mx = Math.max(mx, v); } });
  }
  if (!isFinite(mn)) { host.innerHTML = '<div class="vacio">Sin datos en este periodo.</div>'; return; }
  mn = Math.max(0, mn - (mx - mn) * 0.07); mx += (mx - mn) * 0.07;
  const X = i => m.l + (W - m.l - m.r) * (i - ini) / (n - 1), Y = v => m.t + (H - m.t - m.b) * (1 - (v - mn) / (mx - mn || 1));
  const base = H - m.b;
  let banda = '', tramo = [];
  const cerrar = () => { if (tramo.length > 1) banda += 'M' + tramo.map(i => X(i).toFixed(1) + ' ' + Y(hi[i - ini]).toFixed(1)).join('L') + 'L' + tramo.slice().reverse().map(i => X(i).toFixed(1) + ' ' + Y(lo[i - ini]).toFixed(1)).join('L') + 'Z'; tramo = []; };
  for (let i = ini; i <= fin; i++) { if (hi[i - ini] != null) tramo.push(i); else cerrar(); } cerrar();
  const paso0 = (mx - mn) / 4, mag = Math.pow(10, Math.floor(Math.log10(paso0 || 1))), paso = [1, 2, 2.5, 5, 10].map(k => k * mag).find(p => p >= paso0) || mag * 10;
  let rej = '';
  for (let v = Math.ceil(mn / paso) * paso; v <= mx; v += paso) rej += `<line x1="${m.l}" x2="${W - m.r}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}" stroke="var(--linea)"/><text x="${m.l - 8}" y="${(Y(v) + 4).toFixed(1)}" text-anchor="end" font-size="12" fill="var(--tinta-3)">${nf.format(v)}</text>`;
  let ejes = '';
  for (let i = ini; i <= fin; i++) {
    const d = dia(i), mesIni = d.getUTCDate() === 1, lun = d.getUTCDay() === 1;
    if ((n > 75 && mesIni) || (n <= 75 && n > 24 && lun) || (n <= 24 && (i - ini) % 3 === 0)) {
      const txt = n > 75 ? MES[d.getUTCMonth()] + (d.getUTCMonth() === 0 || i - ini < 31 ? ' ' + String(d.getUTCFullYear()).slice(2) : '') : fCorta(i);
      ejes += `<text x="${X(i).toFixed(1)}" y="${H - 8}" text-anchor="${i > fin - n * 0.04 ? 'end' : 'middle'}" font-size="12" fill="var(--tinta-3)">${txt}</text>`;
    }
  }
  const zonas = (o.zonas || []).filter(z => z.b >= ini && z.a <= fin).map(z => {
    const a = X(Math.max(z.a - 0.5, ini)), b = X(Math.min(z.b + 0.5, fin));
    return `<rect x="${a.toFixed(1)}" y="${m.t}" width="${Math.max(b - a, 3).toFixed(1)}" height="${base - m.t}" fill="var(--baja)" opacity="${z.fuerte ? 0.16 : 0.08}"/>`;
  }).join('');
  let cal = '';
  if (o.cal) {
    o.cal.campanias.forEach(([a, b]) => { if (b >= ini && a <= fin) cal += `<rect x="${X(Math.max(a, ini)).toFixed(1)}" y="${base + 7}" width="${Math.max(X(Math.min(b, fin)) - X(Math.max(a, ini)), 2).toFixed(1)}" height="4" rx="2" fill="var(--tinta-3)" opacity=".55"/>`; });
    o.cal.festivos.forEach(([t]) => { if (t >= ini && t <= fin) cal += `<path d="M${X(t).toFixed(1)} ${base + 5}l4 4-4 4-4-4z" fill="var(--tinta-2)"/>`; });
  }
  const zf = o.rotular ? (o.zonas || []).find(z => z.fuerte && z.a >= ini && z.a <= fin) : null;
  const rotulo = zf ? `<text x="${Math.min(X(zf.a) + 6, W - m.r - 96).toFixed(1)}" y="${m.t + 15}" font-size="12" font-weight="600" fill="var(--baja)">Desde el ${fCorta(zf.a)}</text>` : '';
  host.classList.toggle('trazar', !!o.trazar);
  host.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(o.etiqueta || 'Ventas diarias reales frente a lo habitual')}">
    ${rej}${ejes}${zonas}<path d="${banda}" fill="var(--banda)" opacity=".9"/>
    <path d="${camino(o.e, o.off, ini, fin, X, Y)}" fill="none" stroke="var(--habitual)" stroke-width="1.5" stroke-dasharray="5 4"/>
    <path class="real" pathLength="1" d="${camino(o.r, o.off, ini, fin, X, Y)}" fill="none" stroke="var(--serie)" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>
    ${rotulo}${cal}<line class="cruz" y1="${m.t}" y2="${base}" stroke="var(--tinta-3)" visibility="hidden"/>
    <circle class="pto" r="4.5" fill="var(--serie)" stroke="var(--sup)" stroke-width="2" visibility="hidden"/>
    <rect class="zona" x="${m.l}" y="${m.t}" width="${W - m.l - m.r}" height="${base - m.t + 16}" fill="transparent"/></svg>`;
  const svg = $('svg', host), cruz = $('.cruz', svg), pto = $('.pto', svg);
  $('.zona', svg).addEventListener('pointermove', ev => {
    const b = svg.getBoundingClientRect(), x = (ev.clientX - b.left) / b.width * W;
    const i = clamp(Math.round(ini + (x - m.l) / (W - m.l - m.r) * (n - 1)), ini, fin), r = R(i), e = Eh(i);
    if (r == null) return;
    cruz.setAttribute('x1', X(i)); cruz.setAttribute('x2', X(i)); cruz.setAttribute('visibility', 'visible');
    pto.setAttribute('cx', X(i)); pto.setAttribute('cy', Y(r)); pto.setAttribute('visibility', 'visible');
    let extra = '';
    if (o.cal) {
      const f = o.cal.festivos.find(([t]) => t === i); if (f) extra += `<br>Festivo${f[1] ? ': ' + esc(f[1]) : ''}`;
      const c = o.cal.campanias.find(([a, b2]) => i >= a && i <= b2); if (c) extra += `<br>${esc(c[2] || 'Campaña activa')}`;
    }
    verTip(`<b>${DSEM[dia(i).getUTCDay()]}, ${fLarga(i)}</b><br>Real: ${eur(r)}` + (e != null ? `<br>Lo habitual: ${eur(e)}<br>Diferencia: ${pct((r / e - 1) * 100)}` : '') + extra, ev.clientX, ev.clientY);
  });
  svg.addEventListener('pointerleave', () => { sinTip(); cruz.setAttribute('visibility', 'hidden'); pto.setAttribute('visibility', 'hidden'); });
}

/* Miniatura sin ejes: para la lista de "qué mirar primero" y para los canales */
function mini(o, W = 240, H = 62) {
  const ini = Math.max(o.ini, o.off, 0), fin = Math.min(o.fin, o.off + o.r.length - 1), n = fin - ini + 1;
  if (n < 3) return '';
  let mn = Infinity, mx = -Infinity;
  for (let i = ini; i <= fin; i++) [o.r[i - o.off], o.e[i - o.off]].forEach(v => { if (v != null) { mn = Math.min(mn, v); mx = Math.max(mx, v); } });
  if (!isFinite(mn)) return '';
  const X = i => 1 + (W - 2) * (i - ini) / (n - 1), Y = v => 3 + (H - 6) * (1 - (v - mn) / (mx - mn || 1));
  const zonas = (o.zonas || []).filter(z => z.b >= ini && z.a <= fin).map(z => `<rect x="${X(Math.max(z.a, ini)).toFixed(1)}" y="0" width="${Math.max(X(Math.min(z.b, fin)) - X(Math.max(z.a, ini)), 2).toFixed(1)}" height="${H}" fill="var(--baja)" opacity=".14"/>`).join('');
  return `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" preserveAspectRatio="none" aria-hidden="true">${zonas}<path d="${camino(o.e, o.off, ini, fin, X, Y)}" fill="none" stroke="var(--habitual)" stroke-width="1" stroke-dasharray="3 3" vector-effect="non-scaling-stroke"/><path d="${camino(o.r, o.off, ini, fin, X, Y)}" fill="none" stroke="var(--serie)" stroke-width="1.5" stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg>`;
}
const zonaDe = (a, fuerte = true) => ({ a: Math.max(a.t0, 0), b: a.t1, fuerte });

/* ------------------------------------------------------------------ pulso de la red */
const mezcla = v => {
  if (v == null) return null;
  const m = Math.abs(v), paso = m < 2 ? 0 : m < 5 ? 28 : m < 9 ? 48 : m < 14 ? 68 : m < 20 ? 86 : 100;
  return paso === 0 ? 'var(--celda)' : `color-mix(in oklab, var(--${v < 0 ? 'baja' : 'sube'}) ${paso}%, var(--celda))`;
};
function pulso(host, o) {
  const ns = D.n_sem, sem = Math.min(o.semanas, ns), w0 = ns - sem;
  const cw = o.compacto ? 13 : 15, ch = o.compacto ? 13 : 16, g = 2, etq = o.compacto ? 132 : 168, der = 70, cabH = 22;
  const iniSem = w => N - 7 * (ns - w);
  const media4 = id => { const v = D.matriz[id].slice(-4).filter(x => x != null); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null; };
  const nAl = new Map(); PRINC.forEach(a => { if (a.tipo_alerta !== 'mercado' && a.t1 >= iniSem(w0)) nAl.set(a.restaurante_id, (nAl.get(a.restaurante_id) || 0) + 1); });
  const orden = { desv: (a, b) => (media4(a.id) ?? 99) - (media4(b.id) ?? 99), nombre: (a, b) => a.nombre.localeCompare(b.nombre, 'es'), alertas: (a, b) => (nAl.get(b.id) || 0) - (nAl.get(a.id) || 0) }[o.orden];
  const grupos = new Map();
  D.restaurantes.forEach(r => { const k = o.grupo === 'pais' ? (PAIS[r.pais] || r.pais) : o.grupo === 'marca' ? r.marca : ''; (grupos.get(k) || grupos.set(k, []).get(k)).push(r); });
  const W = etq + sem * (cw + g) + der;
  let y = 18, cuerpo = '', meses = '';
  for (let w = w0; w < ns; w++) { const d = dia(iniSem(w)); if (d.getUTCDate() <= 7) meses += `<text x="${etq + (w - w0) * (cw + g)}" y="11" font-size="11" fill="var(--tinta-3)">${MES[d.getUTCMonth()]}${d.getUTCMonth() === 0 ? ' ' + String(d.getUTCFullYear()).slice(2) : ''}</text>`; }
  [...grupos.entries()].sort((a, b) => b[1].length - a[1].length).forEach(([nombre, lista]) => {
    if (nombre) {
      cuerpo += `<text x="0" y="${y + 15}" font-size="12.5" font-weight="700" fill="var(--tinta)">${esc(nombre)}</text><text x="${etq - 10}" y="${y + 15}" text-anchor="end" font-size="11.5" fill="var(--tinta-3)">${lista.length}</text>`;
      const pais = lista[0].pais;
      if (o.grupo === 'pais') PRINC.filter(a => a.tipo_alerta === 'mercado' && a.pais === pais).forEach(a => {
        const w = Math.floor((a.t0 - iniSem(0)) / 7); if (w < w0 || w >= ns) return;
        const x = etq + (w - w0) * (cw + g) + cw / 2;
        cuerpo += `<path class="mk" data-a="${a.alerta_id}" d="M${x - 4.5} ${y + 8}h9l-4.5 7z" fill="var(--tinta-2)" style="cursor:pointer"/>`;
      });
      y += cabH;
    }
    lista.slice().sort(orden).forEach(r => {
      const fila = D.matriz[r.id]; let celdas = '';
      for (let w = w0; w < ns; w++) {
        const v = fila[w], x = etq + (w - w0) * (cw + g);
        celdas += v == null ? `<rect x="${x + 0.5}" y="${y + 0.5}" width="${cw - 1}" height="${ch - 1}" rx="2" fill="none" stroke="var(--linea)"/>`
          : `<rect class="c" data-w="${w}" x="${x}" y="${y}" width="${cw}" height="${ch}" rx="2" style="fill:${mezcla(v)}"/>`;
      }
      PRINC.filter(a => a.restaurante_id === r.id && a.prioridad === 'Alta').forEach(a => {
        const w = Math.floor((Math.max(a.t0, 0) - iniSem(0)) / 7); if (w < w0 || w >= ns) return;
        celdas += `<circle cx="${etq + (w - w0) * (cw + g) + cw / 2}" cy="${y + ch / 2}" r="2.3" fill="var(--tinta)" pointer-events="none"/>`;
      });
      const m4 = media4(r.id), ab = ABIERTAS.filter(a => a.restaurante_id === r.id).length;
      cuerpo += `<g class="fila-r" data-r="${r.id}"><rect x="0" y="${y - 1}" width="${W}" height="${ch + 2}" fill="transparent"/>
        <text class="nom" x="0" y="${y + ch - 3.5}" font-size="${o.compacto ? 11.5 : 12.5}" fill="var(--tinta-2)">${esc(r.nombre)}</text>${celdas}
        <text x="${etq + sem * (cw + g) + 50}" y="${y + ch - 3.5}" text-anchor="end" font-size="11.5" font-weight="600" fill="var(--tinta)">${m4 == null ? '' : pct(m4, 0)}</text>
        ${ab ? `<circle cx="${etq + sem * (cw + g) + 61}" cy="${y + ch / 2}" r="4" fill="var(--faro)" stroke="var(--aviso)"/>` : ''}</g>`;
      y += ch + g;
    });
    y += 8;
  });
  host.innerHTML = `<svg viewBox="0 0 ${W} ${y}" width="${W}" height="${y}" role="img" aria-label="Desviación semanal de cada restaurante frente a su nivel anterior">${meses}
    <text x="${etq + sem * (cw + g) + 50}" y="11" text-anchor="end" font-size="11" fill="var(--tinta-3)">4 sem.</text>${cuerpo}</svg>`;
  const svg = $('svg', host);
  svg.addEventListener('pointermove', ev => {
    const c = ev.target.closest('.c'), mk = ev.target.closest('.mk');
    if (mk) { const a = POR_ID.get(mk.dataset.a); return verTip(`<b>Movimiento de mercado</b><br>${esc(a.titulo)}`, ev.clientX, ev.clientY); }
    if (!c) return sinTip();
    const r = REST.get(c.closest('.fila-r').dataset.r), w = +c.dataset.w, v = D.matriz[r.id][w];
    verTip(`<b>${esc(r.nombre)}</b><br>Semana del ${fCorta(iniSem(w))}<br>${pct(v)} frente a su nivel anterior`, ev.clientX, ev.clientY);
  });
  svg.addEventListener('pointerleave', sinTip);
  svg.addEventListener('click', ev => {
    const mk = ev.target.closest('.mk'); if (mk) return ir('a-' + mk.dataset.a);
    const f = ev.target.closest('.fila-r'); if (f) ir('r-' + f.dataset.r);
  });
}
const ESCALA = `<div class="escala"><span>−20 % o menos</span><span class="tramo">${[-25, -16, -11, -7, -3, 0, 3, 7, 11, 16, 25].map(v => `<i style="background:${mezcla(v)}"></i>`).join('')}</span><span>+20 % o más</span>
  <span class="marca-a"><i></i>empieza una alerta de prioridad alta</span><span class="marca-a"><i class="ab"></i>tiene una alerta abierta</span></div>`;

/* ------------------------------------------------------------------ mapa de la red */
const colorPunto = v => v == null ? 'var(--tinta-3)' : Math.abs(v) < 2 ? 'var(--punto)' : `color-mix(in oklab, var(--${v < 0 ? 'baja' : 'sube'}) ${Math.abs(v) < 5 ? 45 : Math.abs(v) < 10 ? 72 : 100}%, var(--punto))`;
function mapa(host, o = {}) {
  const M = D.mapa, P = (lat, lon) => [(lon - M.lon0) * M.c * M.k, (M.lat1 - lat) * M.k];
  const rs = D.restaurantes.filter(r => r.lat != null).map(r => { const [x, y] = P(r.lat, r.lon); return { r, x, y, v: media4(r.id), ab: ABIERTAS.filter(a => a.restaurante_id === r.id).length }; });
  if (!rs.length) { host.innerHTML = '<div class="vacio"><b>No hay ubicaciones</b>El maestro de restaurantes no trae provincia ni coordenadas reconocibles.</div>'; return; }
  let x0 = Math.min(...rs.map(d => d.x)), x1 = Math.max(...rs.map(d => d.x)), y0 = Math.min(...rs.map(d => d.y)), y1 = Math.max(...rs.map(d => d.y));
  const mg = Math.max(34, (x1 - x0) * 0.07); x0 -= mg; x1 += mg; y0 -= mg; y1 += mg;
  const asp = o.aspecto || 1.5; let w = x1 - x0, h = y1 - y0;
  if (w / h < asp) { const nw = h * asp; x0 -= (nw - w) / 2; w = nw; } else { const nh = w / asp; y0 -= (nh - h) / 2; h = nh; }
  const u = w / 100, vmax = Math.max(...rs.map(d => d.r.vol || 1)), propios = new Set(rs.map(d => d.r.pais));
  const rad = d => u * (o.escala || 1) * (0.62 + 0.85 * Math.sqrt((d.r.vol || 1) / vmax)) * (o.foco ? (d.r.id === o.foco ? 1.5 : 0.75) : 1);
  rs.sort((a, b) => (a.r.id === o.foco) - (b.r.id === o.foco) || a.ab - b.ab || (b.v ?? 0) - (a.v ?? 0));
  host.classList.add('mapa');
  host.innerHTML = `<svg viewBox="${x0.toFixed(1)} ${y0.toFixed(1)} ${w.toFixed(1)} ${h.toFixed(1)}" role="img" aria-label="Mapa de restaurantes coloreados por su desviación de las últimas cuatro semanas">
    ${M.paises.map(p => `<path class="pais ${propios.has(p.iso) ? 'propio' : ''}" d="${p.d}"/>`).join('')}
    ${rs.map(d => (d.ab && !o.foco) || d.r.id === o.foco ? `<circle class="anillo" cx="${d.x.toFixed(1)}" cy="${d.y.toFixed(1)}" r="${rad(d).toFixed(2)}" stroke-width="${(u * 0.32).toFixed(2)}"><animate attributeName="r" values="${rad(d).toFixed(2)};${(rad(d) * 2.8).toFixed(2)}" dur="2.4s" repeatCount="indefinite"/><animate attributeName="opacity" values=".95;0" dur="2.4s" repeatCount="indefinite"/></circle>` : '').join('')}
    ${rs.map(d => `<circle class="r" data-r="${d.r.id}" cx="${d.x.toFixed(1)}" cy="${d.y.toFixed(1)}" r="${rad(d).toFixed(2)}" style="fill:${colorPunto(d.v)}" stroke="${d.ab ? 'var(--faro)' : 'var(--sup)'}" stroke-width="${(u * (d.ab ? 0.34 : 0.22)).toFixed(2)}" opacity="${o.foco && d.r.id !== o.foco ? 0.4 : 1}"/>`).join('')}</svg>
    ${o.sinLeyenda ? '' : `<div class="mapa-ley"><span><i style="background:var(--baja)"></i>vende por debajo de su nivel</span><span><i style="background:var(--punto)"></i>en su nivel</span><span><i style="background:var(--sube)"></i>por encima</span><span><i class="an"></i>tiene una alerta abierta</span><span>El tamaño indica las ventas del local.</span></div>`}`;
  const svg = $('svg', host);
  svg.addEventListener('pointermove', ev => {
    const c = ev.target.closest('.r'); if (!c) return sinTip();
    const d = rs.find(x => x.r.id === c.dataset.r);
    verTip(`<b>${esc(d.r.nombre)}</b><br>${esc(d.r.marca)}, ${esc(d.r.provincia)}<br>Últimas 4 semanas: ${d.v == null ? 'sin dato' : pct(d.v)}${d.ab ? `<br>${plural(d.ab, 'alerta abierta', 'alertas abiertas')}` : ''}`, ev.clientX, ev.clientY);
  });
  svg.addEventListener('pointerleave', sinTip);
  svg.addEventListener('click', ev => { const c = ev.target.closest('.r'); if (c) ir('r-' + c.dataset.r); });
}

/* Ventas semanales de toda la red frente a lo habitual */
function redSemanal(n = 26) {
  const ks = D.restaurantes.map(r => r.id + '|TOTAL').filter(k => D.series[k]), out = [];
  for (let w = n - 1; w >= 0; w--) {
    const b = HOY - 7 * w, a = b - 6; let r = 0, e = 0;
    if (a < 0) continue;
    ks.forEach(k => { const S = D.series[k]; for (let i = a; i <= b; i++) if (S.r[i] != null && S.e[i] != null) { r += S.r[i]; e += S.e[i]; } });
    out.push({ a, r, e, p: e > 0 ? (r / e - 1) * 100 : 0 });
  }
  return out;
}
function barrasRed(host, sem) {
  const W = Math.max(320, Math.round(host.clientWidth || 520)), H = 96, tope = Math.max(1.2, ...sem.map(s => Math.abs(s.p))), bw = (W - 4) / sem.length, y0 = H / 2 + 2, esc2 = (H / 2 - 8) / tope;
  host.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Desviación semanal de las ventas de toda la red frente a lo habitual">
    <line x1="0" x2="${W}" y1="${y0}" y2="${y0}" stroke="var(--linea)"/>
    ${sem.map((s, i) => { const h = Math.max(1.5, Math.abs(s.p) * esc2); return `<rect class="b" data-i="${i}" x="${(2 + i * bw + 1).toFixed(1)}" y="${(s.p < 0 ? y0 : y0 - h).toFixed(1)}" width="${Math.max(bw - 2, 2).toFixed(1)}" height="${h.toFixed(1)}" rx="2" fill="var(--${s.p < 0 ? 'baja' : 'sube'})" opacity="${i >= sem.length - 4 ? 1 : 0.62}"/><rect data-i="${i}" x="${(2 + i * bw).toFixed(1)}" y="0" width="${bw.toFixed(1)}" height="${H}" fill="transparent"/>`; }).join('')}</svg>`;
  const svg = $('svg', host);
  svg.addEventListener('pointermove', ev => { const b = ev.target.closest('[data-i]'); if (!b) return sinTip(); const x = sem[+b.dataset.i]; verTip(`<b>Semana del ${fCorta(x.a)}</b><br>Vendido: ${eur(x.r)}<br>Lo habitual: ${eur(x.e)}<br>Diferencia: ${pct(x.p)}`, ev.clientX, ev.clientY); });
  svg.addEventListener('pointerleave', sinTip);
}

/* Lo que se ha dejado de vender (o se ha vendido de más), acumulado día a día */
function acumulado(host, a) {
  const s = serieDe(a), t0 = Math.max(a.t0, s.off, 0), pts = []; let ac = 0;
  for (let i = t0; i <= Math.min(a.t1, s.off + s.r.length - 1); i++) { const r = s.r[i - s.off], e = s.e[i - s.off]; if (r != null && e != null) ac += r - e; pts.push([i, ac]); }
  if (pts.length < 4) { host.innerHTML = ''; return; }
  if (ac && Math.abs(a.impacto_eur / ac - 1) < 0.15) { const k = a.impacto_eur / ac; pts.forEach(p => { p[1] *= k; }); ac = a.impacto_eur; }
  const proy = a.estado === 'abierta' && a.impacto_proyectado_4s_eur != null ? a.impacto_proyectado_4s_eur : null;
  const W = Math.max(280, Math.round(host.clientWidth || 380)), H = 170, m = { l: 8, r: 8, t: 22, b: 22 }, fin = pts.at(-1)[0] + (proy != null ? 28 : 0);
  const vals = [0, ...pts.map(p => p[1]), proy != null ? ac + proy : 0], mn = Math.min(...vals), mx = Math.max(...vals);
  const X = i => m.l + (W - m.l - m.r) * (i - t0) / Math.max(fin - t0, 1), Y = v => m.t + (H - m.t - m.b) * (1 - (v - mn) / (mx - mn || 1));
  const col = ac < 0 ? 'var(--baja)' : 'var(--sube)', linea = pts.map((p, k) => (k ? 'L' : 'M') + X(p[0]).toFixed(1) + ' ' + Y(p[1]).toFixed(1)).join('');
  const ux = X(pts.at(-1)[0]), uy = Y(ac), derecha = ux > W * 0.6;
  host.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Diferencia acumulada frente a lo habitual durante el episodio">
    <path d="${linea}L${ux.toFixed(1)} ${Y(0).toFixed(1)}L${X(t0).toFixed(1)} ${Y(0).toFixed(1)}Z" fill="${col}" opacity=".16"/>
    <line x1="${m.l}" x2="${W - m.r}" y1="${Y(0).toFixed(1)}" y2="${Y(0).toFixed(1)}" stroke="var(--linea-2)"/>
    <path d="${linea}" fill="none" stroke="${col}" stroke-width="2" stroke-linejoin="round"/>
    ${proy != null ? `<path d="M${ux.toFixed(1)} ${uy.toFixed(1)}L${X(fin).toFixed(1)} ${Y(ac + proy).toFixed(1)}" fill="none" stroke="${col}" stroke-width="2" stroke-dasharray="4 4"/>` : ''}
    <circle cx="${ux.toFixed(1)}" cy="${uy.toFixed(1)}" r="4" fill="${col}" stroke="var(--sup)" stroke-width="2"/>
    <text x="${(ux + (derecha && proy == null ? -8 : 8)).toFixed(1)}" y="${(uy + (ac < 0 ? -9 : 16)).toFixed(1)}" text-anchor="${derecha && proy == null ? 'end' : 'start'}" font-size="13" font-weight="700" fill="var(--tinta)">${eur(ac)}</text>
    <text x="${m.l}" y="${H - 5}" font-size="12" fill="var(--tinta-3)">${fCorta(t0)}</text><text x="${ux.toFixed(1)}" y="${H - 5}" text-anchor="middle" font-size="12" fill="var(--tinta-3)">${fCorta(pts.at(-1)[0])}</text>
    <rect class="zona" x="${m.l}" y="0" width="${ux - m.l}" height="${H}" fill="transparent"/></svg>`;
  const svg = $('svg', host);
  $('.zona', svg).addEventListener('pointermove', ev => { const b = svg.getBoundingClientRect(), x = (ev.clientX - b.left) / b.width * W; const k = clamp(Math.round((x - m.l) / Math.max(ux - m.l, 1) * (pts.length - 1)), 0, pts.length - 1); verTip(`<b>${fLarga(pts[k][0])}</b><br>Acumulado: ${eur(pts[k][1])}`, ev.clientX, ev.clientY); });
  svg.addEventListener('pointerleave', sinTip);
}

/* Qué días de la semana fallan: media real frente a lo habitual dentro del episodio */
function porDiaSemana(host, a) {
  const s = serieDe(a), R = Array(7).fill(0), Eh = Array(7).fill(0), n = Array(7).fill(0);
  for (let i = Math.max(a.t0, s.off, 0); i <= Math.min(a.t1, s.off + s.r.length - 1); i++) { const r = s.r[i - s.off], e = s.e[i - s.off]; if (r == null || e == null) continue; const d = (dia(i).getUTCDay() + 6) % 7; R[d] += r; Eh[d] += e; n[d]++; }
  if (n.some(x => !x)) { host.innerHTML = ''; return; }
  const W = Math.max(280, Math.round(host.clientWidth || 380)), H = 170, m = { t: 8, b: 40 }, g = W / 7, tope = Math.max(...R.map((r, d) => Math.max(r, Eh[d]) / n[d])), Y = v => m.t + (H - m.t - m.b) * (1 - v / tope), bw = Math.min(22, g * 0.3);
  host.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Venta media por día de la semana durante el episodio, real frente a lo habitual">
    ${R.map((r, d) => { const rv = r / n[d], ev = Eh[d] / n[d], cx = g * d + g / 2, p = (rv / ev - 1) * 100;
      return `<g data-d="${d}"><rect x="${(g * d).toFixed(1)}" y="0" width="${g.toFixed(1)}" height="${H}" fill="transparent"/>
        <rect x="${(cx - bw - 1).toFixed(1)}" y="${Y(ev).toFixed(1)}" width="${bw}" height="${(H - m.b - Y(ev)).toFixed(1)}" rx="3" fill="var(--habitual)" opacity=".45"/>
        <rect x="${(cx + 1).toFixed(1)}" y="${Y(rv).toFixed(1)}" width="${bw}" height="${(H - m.b - Y(rv)).toFixed(1)}" rx="3" fill="var(--serie)"/>
        <text x="${cx.toFixed(1)}" y="${H - 23}" text-anchor="middle" font-size="12" fill="var(--tinta-2)">${DSEM[(d + 1) % 7].slice(0, 3)}</text>
        <text x="${cx.toFixed(1)}" y="${H - 6}" text-anchor="middle" font-size="12" font-weight="700" fill="var(--tinta)">${pct(p, 0)}</text></g>`; }).join('')}
    <line x1="0" x2="${W}" y1="${H - m.b}" y2="${H - m.b}" stroke="var(--linea-2)"/></svg>`;
  const svg = $('svg', host);
  svg.addEventListener('pointermove', ev => { const gd = ev.target.closest('[data-d]'); if (!gd) return sinTip(); const d = +gd.dataset.d; verTip(`<b>${DSEM[(d + 1) % 7]}</b> (${plural(n[d], 'día', 'días')})<br>Media real: ${eur(R[d] / n[d])}<br>Lo habitual: ${eur(Eh[d] / n[d])}`, ev.clientX, ev.clientY); });
  svg.addEventListener('pointerleave', sinTip);
}

/* ------------------------------------------------------------------ navegación */
const TITULO = { hoy: 'Qué mirar hoy', alertas: 'Alertas', red: 'Pulso de la red', informe: 'Informe de la semana', metodo: 'Cómo funciona y cuánto acierta' };
function ir(h) { if (location.hash === '#' + h) pintar(); else location.hash = h; }
function leerHash() {
  const h = location.hash.slice(1);
  if (h.startsWith('a-') && POR_ID.has(h.slice(2))) { let a = POR_ID.get(h.slice(2)); if (a.agrupada_en && POR_ID.has(a.agrupada_en)) a = POR_ID.get(a.agrupada_en); E.vista = 'alertas'; E.alerta = a.alerta_id; if (a.t1 < N - E.f.periodo && E.f.periodo) E.f.periodo = 0; }
  else if (h.startsWith('r-') && REST.has(h.slice(2))) { E.vista = 'rest'; E.rest = h.slice(2); }
  else E.vista = TITULO[h] ? h : 'hoy';
}
function pintarNav() {
  $('#nav').innerHTML = [['hoy', 'Hoy'], ['alertas', 'Alertas'], ['red', 'Red'], ['informe', 'Informe'], ['metodo', 'Método']].map(([k, t]) =>
    `<a href="#${k}" ${E.vista === k || (k === 'red' && E.vista === 'rest') ? 'aria-current="page"' : ''}>${svgI(k)}<span>${t}</span>${k === 'alertas' && ABIERTAS.length ? `<span class="cuenta" title="Alertas abiertas">${ABIERTAS.length}</span>` : ''}</a>`).join('');
}
function pintar() {
  sinTip(); leerHash(); pintarNav();
  const v = $('#vista'), clave = E.vista + (E.vista === 'rest' ? E.rest : ''), llega = clave !== E.claveVista;
  E.claveVista = clave; v.classList.toggle('llega', llega); if (llega) E.trazar = true;
  $('#titulo-vista').textContent = E.vista === 'rest' ? REST.get(E.rest).nombre : TITULO[E.vista];
  ({ hoy: vistaHoy, alertas: vistaAlertas, red: vistaRed, informe: vistaInforme, metodo: vistaMetodo, rest: vistaRest })[E.vista](v);
  if (E.vista !== 'alertas') v.scrollTop = 0;
}

/* ------------------------------------------------------------------ vista: hoy */
function vistaHoy(v) {
  const rec30 = PRINC.filter(a => a.t1 >= N - 30), nuevas7 = PRINC.filter(a => a.td >= N - 7);
  const caidas = rec30.filter(a => a.direccion === 'caída' && a.tipo_alerta !== 'mercado');
  const suma = caidas.reduce((s, a) => s + a.impacto_eur, 0), nRest = new Set(caidas.map(a => a.restaurante_id)).size;
  const altas = rec30.filter(a => a.prioridad === 'Alta').length;
  const primero = rec30.filter(a => a.tipo_alerta !== 'recuperacion' && VAL[a.alerta_id] !== 'ruido')
    .sort((a, b) => (b.estado === 'abierta') - (a.estado === 'abierta') || b.score - a.score).slice(0, 6);
  const titular = ABIERTAS.length
    ? `${plural(ABIERTAS.length, 'alerta sigue abierta', 'alertas siguen abiertas')} y ${nuevas7.length === 1 ? 'una es' : nuevas7.length + ' son'} de esta semana`
    : nuevas7.length ? `${plural(nuevas7.length, 'alerta nueva', 'alertas nuevas')} esta semana, ninguna sigue abierta` : 'Semana tranquila: ninguna alerta nueva ni abierta';
  const porCanal = new Map(), porMarca = new Map();
  caidas.forEach(a => { porCanal.set(a.canal, (porCanal.get(a.canal) || 0) + a.impacto_eur); const k = `${a.marca}, ${PAIS[a.pais] || a.pais}`; porMarca.set(k, (porMarca.get(k) || 0) + a.impacto_eur); });
  const barras = m => { const xs = [...m.entries()].sort((a, b) => a[1] - b[1]).slice(0, 5), top = Math.abs(xs[0]?.[1] || 1); return xs.map(([k, val]) => `<span>${esc(k)}</span><span class="pista"><i style="width:${(Math.abs(val) / top * 100).toFixed(0)}%"></i></span><span class="v">${eur(val)}</span>`).join(''); };
  const mercado = PRINC.filter(a => a.tipo_alerta === 'mercado' && a.t1 >= N - 120).sort((a, b) => b.t0 - a.t0).slice(0, 4);
  const sem = redSemanal(26), u4 = sem.slice(-4), r4 = u4.reduce((x, y) => x + y.r, 0), e4 = u4.reduce((x, y) => x + y.e, 0), p4 = e4 ? (r4 / e4 - 1) * 100 : 0;
  v.innerHTML = `<div class="hoy">
    <section class="hero">
      <div class="hero-txt">${D.sinteticos ? '<span class="sint">Datos sintéticos de demostración</span>' : ''}
        <h2>${titular}</h2>
        <p>En los últimos 30 días hay ${plural(rec30.length, 'alerta', 'alertas')}, ${altas} de prioridad alta, en ${plural(nRest, 'restaurante', 'restaurantes')}. Datos hasta el ${fLarga(HOY)}.</p>
        <div class="hero-kpis"><div><b>${ABIERTAS.length}</b><span>${ABIERTAS.length === 1 ? 'alerta abierta' : 'alertas abiertas'} ahora mismo</span></div>
          <div><b>${eur(suma)}</b><span>caídas detectadas en 30 días</span></div>
          <div><b>${pct(p4)}</b><span>toda la red frente a lo habitual, 4 semanas</span></div></div>
        <div class="hero-red"><h3><span>Toda la red, semana a semana, frente a lo habitual</span><b>${eur(r4)} en 4 semanas</b></h3><div id="red-sem"></div></div>
      </div>
      <div class="hero-mapa"><div id="mapa-hero"></div></div>
    </section>
    <div class="col">
      <section class="bloque"><div class="cab"><h3 class="sec">Qué mirar primero</h3><span class="apunte">abiertas primero, luego por prioridad</span></div>
        ${primero.length ? primero.map((a, i) => { const s = serieDe(a); return `<button class="pr-fila" data-ir="a-${a.alerta_id}">
          <span class="n">${i + 1}</span><span class="t">${esc(a.titulo)}</span><span class="imp">${delta(a.impacto_eur, eur(a.impacto_eur))}</span>
          <span class="m">${prio(a)}<span>Prioridad ${a.prioridad.toLowerCase()}</span><span class="punto-sep">${esc(a.tipo_negocio)}</span><span class="punto-sep">${duracion(a)}</span></span>
          <span class="spark">${mini({ ...s, ini: Math.max(a.t0, 0) - 42, fin: Math.min(a.t1 + 10, HOY), zonas: [zonaDe(a)] }, 120, 30)}</span></button>`; }).join('') : '<div class="vacio"><b>Nada pendiente este mes</b>Amplía el periodo en Alertas para ver el histórico.</div>'}
        <div class="pie-bloque"><button class="enlace" data-ir="alertas">Ver las ${rec30.length} alertas del mes</button></div></section>
      ${caidas.length ? `<section class="bloque"><div class="cab"><h3 class="sec">Dónde se concentran las caídas</h3><span class="apunte">últimos 30 días</span></div>
        <div class="conc"><h4>Por canal</h4>${barras(porCanal)}<h4>Por marca y país</h4>${barras(porMarca)}</div></section>` : ''}
    </div>
    <div class="col">
      <section class="bloque"><div class="cab"><h3 class="sec">Pulso de la red</h3><button class="enlace" data-ir="red">Abrir la red completa</button></div>
        <p class="apunte" style="padding:0 18px 10px">Cada fila es un restaurante y cada celda una semana, comparada con su propio nivel anterior. Últimos 6 meses.</p>
        <div class="pulso" id="pulso"></div>${ESCALA}</section>
      ${mercado.length ? `<section class="bloque"><div class="cab"><h3 class="sec">Movimientos de todo el mercado</h3><span class="apunte">una alerta por país, no una por restaurante</span></div>
        <div class="mer">${mercado.map(a => `<button data-ir="a-${a.alerta_id}"><span>${esc(a.titulo)}</span>${delta(a.impacto_eur, eur(a.impacto_eur))}</button>`).join('')}</div></section>` : ''}
    </div></div>`;
  pulso($('#pulso'), { semanas: 26, grupo: 'pais', orden: 'desv', compacto: true });
  mapa($('#mapa-hero'), { aspecto: 1.42 }); barrasRed($('#red-sem'), sem);
}

/* ------------------------------------------------------------------ vista: alertas */
function filtradas() {
  const f = E.f;
  return PRINC.filter(a => (!f.periodo || a.t1 >= N - f.periodo) && (!f.prioridad || a.prioridad === f.prioridad) && (!f.tipo || a.tipo_negocio === f.tipo)
    && (!f.dir || a.direccion === f.dir) && (!f.marca || a.marca === f.marca) && (!f.pais || a.pais === f.pais) && (!f.canal || a.canal === f.canal)
    && (!f.abiertas || a.estado === 'abierta') && (!f.sinRevisar || !VAL[a.alerta_id]));
}
const opciones = (campo, todas, etq = x => x) => `<option value="">${todas}</option>` + [...new Set(PRINC.map(a => a[campo]).filter(Boolean))].sort().map(x => `<option value="${esc(x)}" ${E.f[{ tipo_negocio: 'tipo' }[campo] || campo] === x ? 'selected' : ''}>${esc(etq(x))}</option>`).join('');
function vistaAlertas(v) {
  const xs = filtradas();
  if (!xs.some(a => a.alerta_id === E.alerta)) E.alerta = xs[0]?.alerta_id || null;
  const scroll = $('.filas')?.scrollTop || 0;
  v.innerHTML = `<div class="filtros">
      ${seg('periodo', [[30, '30 días'], [90, '90 días'], [0, 'Todo']], E.f.periodo)}
      ${seg('dir', [['', 'Todas'], ['caída', 'Caídas'], ['subida', 'Subidas']], E.f.dir)}
      <label class="oculto" for="f-prioridad">Prioridad</label><select id="f-prioridad" data-f="prioridad"><option value="">Cualquier prioridad</option>${['Alta', 'Media', 'Baja'].map(p => `<option ${E.f.prioridad === p ? 'selected' : ''}>${p}</option>`).join('')}</select>
      <label class="oculto" for="f-tipo">Tipo</label><select id="f-tipo" data-f="tipo">${opciones('tipo_negocio', 'Cualquier tipo')}</select>
      <label class="oculto" for="f-marca">Marca</label><select id="f-marca" data-f="marca">${opciones('marca', 'Todas las marcas')}</select>
      <label class="oculto" for="f-pais">País</label><select id="f-pais" data-f="pais">${opciones('pais', 'Todos los países', p => PAIS[p] || p)}</select>
      <label class="oculto" for="f-canal">Canal</label><select id="f-canal" data-f="canal">${opciones('canal', 'Todos los canales')}</select>
      <button class="btn" type="button" data-conmuta="abiertas" aria-pressed="${E.f.abiertas}">Solo abiertas</button>
      <button class="btn" type="button" data-conmuta="sinRevisar" aria-pressed="${E.f.sinRevisar}">Sin valorar</button>
      <span class="sep"></span><button class="btn" type="button" id="btn-pesos" aria-pressed="${E.verPesos}">Ajustar prioridad</button>
    </div>
    ${E.verPesos ? `<section class="bloque pesos"><div><h3>Qué significa prioritario lo decides tú</h3><p>Mueve los pesos y la lista se reordena al momento. Los cambios se guardan en este navegador.</p><p style="margin-top:8px"><button class="enlace" id="pesos-reset">Volver a los pesos originales</button></p></div>
      <div class="ctrl">${[['i', 'Euros en juego'], ['s', 'Cuánto se sale de lo normal'], ['p', 'Cuánto dura']].map(([k, t]) => `<label for="peso-${k}">${t}</label><input type="range" id="peso-${k}" data-peso="${k}" min="0" max="100" step="5" value="${Math.round(E.pesos[k] * 100)}"><output id="out-${k}">${Math.round(E.pesos[k] / (E.pesos.i + E.pesos.s + E.pesos.p || 1) * 100)} %</output>`).join('')}</div></section>` : ''}
    <div class="al"><div class="bloque lista"><div class="lista-cab"><span>${plural(xs.length, 'alerta', 'alertas')}, ${eur(xs.filter(a => a.direccion === 'caída').reduce((s, a) => s + a.impacto_eur, 0))} en caídas</span><span>por prioridad</span></div>
      <div class="filas" id="filas">${xs.length ? xs.map(filaAlerta).join('') : '<div class="vacio"><b>Ninguna alerta con estos filtros</b>Amplía el periodo o quita algún filtro.</div>'}</div></div>
      <article class="bloque detalle" id="detalle"></article></div>`;
  $('#filas').scrollTop = scroll;
  detalleAlerta();
}
const filaAlerta = a => `<button class="fila" data-al="${a.alerta_id}" aria-current="${a.alerta_id === E.alerta}">
  <span class="p">${prio(a)}<span class="punt">${Math.round(a.score)}</span></span><span class="t">${esc(a.titulo)}</span>
  <span class="imp">${delta(a.impacto_eur, eur(a.impacto_eur))}</span>
  <span class="sp">${mini({ ...serieDe(a), ini: Math.max(a.t0, 0) - 35, fin: Math.min(a.t1 + 7, HOY), zonas: [zonaDe(a)] }, 84, 22)}</span>
  <span class="m"><span>${esc(a.tipo_negocio)}</span><span class="punto-sep ${a.estado === 'abierta' ? 'ab' : ''}">${duracion(a)}</span>${VAL[a.alerta_id] ? `<span class="punto-sep val">${VAL_TXT[VAL[a.alerta_id]]}</span>` : ''}</span></button>`;

function detalleAlerta() {
  const el = $('#detalle'), a = POR_ID.get(E.alerta);
  if (!a) { el.innerHTML = '<div class="vacio"><b>Selecciona una alerta</b>El detalle aparece aquí.</div>'; return; }
  const merc = a.tipo_alerta === 'mercado', cambio = a.desviacion_actual_pct != null, r = REST.get(a.restaurante_id);
  const hechos = [
    ['Vendido en el periodo', eur(a.real_eur), 'lo habitual: ' + eur(a.esperado_eur)],
    ['Diferencia', eurS(a.impacto_eur), pct(a.desviacion_pct) + ' sobre lo habitual'],
    cambio ? ['Nivel actual', pct(a.desviacion_actual_pct), 'frente a su nivel anterior'] : null,
    a.impacto_proyectado_4s_eur != null ? ['Si sigue igual', eurS(a.impacto_proyectado_4s_eur), 'en las próximas 4 semanas'] : null,
  ].filter(Boolean);
  const pal = [['Tickets', a.tickets_pct], ['Ticket medio', a.ticket_medio_pct], merc ? null : ['Restaurantes comparables', a.comparables_pct]].filter(Boolean);
  const tope = Math.max(10, ...pal.map(p => Math.abs(p[1] || 0)));
  const med = [['Euros en juego', a.comp_impacto], ['Se sale de lo normal', a.severidad], ['Duración', a.persistencia]];
  let canales = '';
  if (!merc && r) {
    const hijos = new Map((HIJOS.get(a.alerta_id) || []).map(h => [h.canal, h]));
    const lista = (a.canal === 'Todos los canales' ? r.canales : ['TOTAL', ...r.canales.filter(c => c !== a.canal)]).map(c => {
      const k = r.id + '|' + c, d = desvVentana(k, a.t0, a.t1), s = serieClave(k, r), h = hijos.get(c);
      return `<button class="mini" data-ir="r-${r.id}" title="Abrir la ficha del restaurante"><span class="mt"><span>${c === 'TOTAL' ? 'Todo el restaurante' : esc(c)}</span>${d == null ? '' : delta(d, pctAbs(d))}</span>
        ${mini({ ...s, ini: Math.max(a.t0, 0) - 56, fin: Math.min(a.t1 + 14, HOY), zonas: [zonaDe(a, !!h || c === 'TOTAL')] })}</button>`;
    }).join('');
    canales = `<section><h3 class="sec">${a.canal === 'Todos los canales' ? 'Cómo va cada canal en el mismo periodo' : 'El resto del restaurante en el mismo periodo'}</h3><div class="multi">${lista}</div></section>`;
  }
  el.innerHTML = `
    <div class="d-meta"><span class="prio-txt">${prio(a)}Prioridad ${a.prioridad.toLowerCase()}, ${Math.round(a.score)} de 100</span>
      <span class="chip">${esc(a.tipo_negocio)}</span><span class="chip">${esc(a.canal)}</span>
      <span class="chip ${a.estado === 'abierta' ? 'abierta' : ''}">${a.estado === 'abierta' ? 'Abierta' : 'Cerrada'}</span><span class="chip">${a.alerta_id}</span></div>
    <h2>${esc(a.titulo)}</h2>
    ${r ? `<p class="apunte"><button class="enlace" data-ir="r-${r.id}">${esc(r.nombre)}</button>, ${esc(r.marca)}, ${esc(PAIS[r.pais] || r.pais)}, ${esc(r.provincia)}. ${esc(r.tipologia)}.</p>` : ''}
    <div><p class="d-texto" id="d-texto">${esc(a.explicacion)}</p>${E.ia ? '<p class="ia-nota"><button class="enlace" id="btn-ia">Redactar con IA</button></p>' : ''}</div>
    <div class="revisar"><h3>Qué revisar</h3>${esc(a.recomendacion)}</div>
    <dl class="hechos">${hechos.map(h => `<div><dt>${h[0]}</dt><dd>${h[1]}<small>${esc(h[2])}</small></dd></div>`).join('')}</dl>
    <section class="graf"><div class="graf-cab"><h3 class="sec">Ventas diarias frente a lo habitual</h3>${merc ? '' : seg('rango', [['episodio', 'El episodio'], ['180', '6 meses'], ['todo', 'Todo']], E.rango)}</div>
      <div id="graf"></div>
      <div class="leyenda"><span><i></i>Ventas reales</span><span><i class="h"></i>Lo habitual</span><span><i class="b"></i>Margen normal</span><span><i class="a"></i>Periodo en alerta</span>${merc ? '' : '<span><i class="f"></i>Festivo</span><span><i class="c"></i>Campaña</span>'}</div></section>
    ${!merc && a.dias >= 5 ? `<section><h3 class="sec">Recorrido del episodio</h3><div class="rec">
        <div><b>Empezó el ${fCorta(Math.max(a.t0, 0))}</b><span>${a.direccion === 'caída' ? 'Las ventas empiezan a quedar por debajo' : 'Las ventas empiezan a quedar por encima'}</span></div>
        <div><b>Vigía avisó el ${fCorta(Math.max(a.td, 0))}</b><span>${a.td - a.t0 <= 0 ? 'El mismo día' : 'A los ' + plural(a.td - a.t0, 'día', 'días')}, al confirmar que no era ruido</span></div>
        ${a.estado === 'abierta' ? `<div class="ahora"><b>Hoy, ${fCorta(HOY)}</b><span>Sigue abierta, ${plural(a.dias, 'día', 'días')}</span></div>` : `<div class="fin"><b>Terminó el ${fCorta(a.t1)}</b><span>${a.dias >= U.max_dias_cambio ? 'Pasa a considerarse su nivel normal' : 'Duró ' + plural(a.dias, 'día', 'días')}</span></div>`}</div></section>
    <div class="dos">
      <section class="sub-graf"><h3 class="sec">${a.direccion === 'caída' ? 'Lo que se ha dejado de vender' : 'Lo que se ha vendido de más'}</h3><p class="apunte">Diferencia acumulada frente a lo habitual, día a día.${a.estado === 'abierta' && a.impacto_proyectado_4s_eur != null ? ` La línea discontinua llega a ${eur(a.impacto_eur + a.impacto_proyectado_4s_eur)} si sigue igual 4 semanas más.` : ''}</p><div id="g-acum"></div></section>
      <section class="sub-graf"><h3 class="sec">Qué días de la semana</h3><p class="apunte">Venta media real (color) frente a lo habitual (gris) durante el episodio.</p><div id="g-sem"></div></section>
    </div>` : ''}
    <div class="dos">
      <section><h3 class="sec">De dónde viene</h3><div class="pal">${pal.map(([t, val]) => { const w = Math.abs(val || 0) / tope * 50; return `<span>${t}</span><span class="eje"><i style="${val < 0 ? `right:50%;width:${w}%;background:var(--baja)` : `left:50%;width:${w}%;background:var(--sube)`}"></i></span><span class="v">${pct(val)}</span>`; }).join('')}</div>
        <p class="apunte" style="margin-top:8px">${merc ? 'Ventas = tickets × ticket medio.' : 'Ventas = tickets × ticket medio. Lo de los comparables ya está descontado de la alerta.'}</p></section>
      <section><h3 class="sec">Por qué tiene esta prioridad</h3><div class="med">${med.map(([t, val]) => `<span>${t}</span><span class="pista"><i style="width:${Math.round((val || 0) * 100)}%"></i></span><span>${Math.round((val || 0) * 100)} de 100</span>`).join('')}</div>
        <p style="margin-top:10px;font-size:13.5px"><b>Confianza ${a.confianza.toLowerCase()}.</b> ${esc(a.confianza_motivo ? a.confianza_motivo.charAt(0).toUpperCase() + a.confianza_motivo.slice(1) + '.' : 'Señal moderada.')}</p>
        <p class="apunte" style="margin-top:4px">${a.alertas_previas_12m ? `Esta serie tuvo ${plural(a.alertas_previas_12m, 'alerta', 'alertas')} más en los 12 meses anteriores.` : 'Es la primera alerta de esta serie en 12 meses.'}</p></section>
    </div>
    ${canales}
    <details class="tabla"><summary>Ver los días del episodio en tabla</summary><div class="tabla-scroll" id="tabla"></div></details>
    <div class="valorar"><p>¿Te ha servido esta alerta?</p>
      ${Object.entries(VAL_TXT).map(([k, t]) => `<button class="btn" type="button" data-val="${k}" aria-pressed="${VAL[a.alerta_id] === k}">${t}</button>`).join('')}
      <button class="btn" type="button" id="btn-preg" style="margin-left:auto">Preguntar por esta alerta</button></div>`;
  pintarGrafAlerta(a);
  if ($('#g-acum')) { acumulado($('#g-acum'), a); porDiaSemana($('#g-sem'), a); }
  const s = serieDe(a); let filas = '';
  for (let i = Math.max(a.t0 - 7, s.off, 0); i <= Math.min(a.t1 + 7, s.off + s.r.length - 1); i++) {
    const rr = s.r[i - s.off], e = s.e[i - s.off];
    filas += `<tr><td>${fLarga(i)}${i >= a.t0 && i <= a.t1 ? ', en alerta' : ''}</td><td class="num">${eur(rr)}</td><td class="num">${eur(e)}</td><td class="num">${rr != null && e ? pct((rr / e - 1) * 100) : ''}</td></tr>`;
  }
  $('#tabla').innerHTML = `<table><thead><tr><th>Día</th><th class="num">Real</th><th class="num">Lo habitual</th><th class="num">Diferencia</th></tr></thead><tbody>${filas}</tbody></table>`;
}
function pintarGrafAlerta(a) {
  const s = serieDe(a), t0 = Math.max(a.t0, 0);
  const [ini, fin] = a.serie ? [s.off, s.off + s.r.length - 1] : E.rango === 'todo' ? [0, HOY] : E.rango === '180' ? [Math.max(0, Math.min(t0 - 30, HOY - 180)), HOY] : [t0 - 63, Math.min(a.t1 + 21, HOY)];
  const otras = a.k ? PRINC.filter(b => b.k === a.k && b.alerta_id !== a.alerta_id).map(b => zonaDe(b, false)) : [];
  grafico($('#graf'), { ...s, ini, fin, zonas: [...otras, zonaDe(a)], rotular: true, trazar: E.trazar });
  E.trazar = false;
}

/* ------------------------------------------------------------------ vista: red */
function vistaRed(v) {
  const esMapa = E.red.modo === 'mapa';
  v.innerHTML = `<section class="bloque"><div class="cab"><h2 class="sec">${esMapa ? 'Dónde está cada restaurante y cómo va' : 'Cada restaurante, semana a semana'}</h2>
      ${seg('modo', [['matriz', 'Semanas'], ['mapa', 'Mapa']], E.red.modo)}
      ${esMapa ? '' : seg('semanas', [[26, '6 meses'], [Math.min(52, D.n_sem), 'Un año']], E.red.semanas) + seg('grupo', [['pais', 'Por país'], ['marca', 'Por marca'], ['', 'Sin agrupar']], E.red.grupo)
        + `<label class="oculto" for="red-orden">Orden</label><select id="red-orden" data-red="orden"><option value="desv" ${E.red.orden === 'desv' ? 'selected' : ''}>Primero los que más caen</option><option value="alertas" ${E.red.orden === 'alertas' ? 'selected' : ''}>Primero los que más alertas tienen</option><option value="nombre" ${E.red.orden === 'nombre' ? 'selected' : ''}>Por nombre</option></select>`}</div>
    <p class="apunte" style="padding:0 18px 12px;max-width:68ch">${esMapa ? 'Cada punto es un restaurante. El color indica cuánto ha vendido en las últimas 4 semanas frente a su propio nivel anterior, descontados festivos, campañas y mercado. Pulsa un punto para abrir el restaurante.' : 'El color indica cuánto vendió el restaurante esa semana frente a su propio nivel de las semanas anteriores, una vez descontados festivos, campañas y lo que hicieron los restaurantes comparables. El triángulo sobre un país marca un movimiento de todo el mercado. Pulsa una fila para abrir el restaurante.'}</p>
    ${esMapa ? '<div id="mapa-red"></div>' : '<div class="pulso" id="pulso"></div>' + ESCALA}</section>`;
  if (esMapa) mapa($('#mapa-red'), { aspecto: 2.1, escala: 0.62 }); else pulso($('#pulso'), { ...E.red, compacto: false });
}

/* ------------------------------------------------------------------ vista: restaurante */
function vistaRest(v) {
  const r = REST.get(E.rest), mias = PRINC.filter(a => a.restaurante_id === r.id).sort((a, b) => b.t0 - a.t0);
  const todas = AL.filter(a => a.restaurante_id === r.id);
  const ab = mias.filter(a => a.estado === 'abierta').length, ca = mias.filter(a => a.direccion === 'caída').reduce((s, a) => s + a.impacto_eur, 0);
  const m4 = D.matriz[r.id].slice(-4).filter(x => x != null), ult = m4.length ? m4.reduce((a, b) => a + b, 0) / m4.length : null;
  v.innerHTML = `<div class="rest">
    <div class="r-cab"><div><h2>${esc(r.nombre)}</h2><p>${esc(r.marca)}, ${esc(PAIS[r.pais] || r.pais)}, ${esc(r.provincia)} (zona ${esc(r.zona)}). ${esc(r.tipologia)}.${r.apertura ? ' Abrió el ' + fLarga(Math.round((Date.parse(r.apertura) - F0) / DIA)) + '.' : ''}${r.cierre ? ' Cerró el ' + fLarga(Math.round((Date.parse(r.cierre) - F0) / DIA)) + '.' : ''}</p></div>
      <div id="mapa-loc" style="width:230px;margin-left:auto" class="bloque"></div></div>
    <dl class="hechos"><div><dt>Últimas 4 semanas</dt><dd>${ult == null ? 'sin dato' : pct(ult)}<small>frente a su nivel anterior</small></dd></div>
      <div><dt>Alertas abiertas</dt><dd>${ab}<small>${plural(mias.length, 'alerta', 'alertas')} en el periodo cargado</small></dd></div>
      <div><dt>Caídas acumuladas</dt><dd>${eur(ca)}<small>suma de las alertas de caída</small></dd></div>
      <div><dt>Canales</dt><dd>${r.canales.length}<small>${esc(r.canales.join(', '))}</small></dd></div></dl>
    <section class="bloque"><div class="cab"><h3 class="sec">Ventas diarias de todo el restaurante</h3>${seg('rangoR', [[90, '3 meses'], [180, '6 meses'], [0, 'Todo']], E.rangoR)}</div>
      <div class="pad"><div class="graf"><div id="graf"></div><div class="leyenda"><span><i></i>Ventas reales</span><span><i class="h"></i>Lo habitual</span><span><i class="b"></i>Margen normal</span><span><i class="a"></i>Periodos en alerta</span><span><i class="f"></i>Festivo</span><span><i class="c"></i>Campaña</span></div></div></div></section>
    <section class="bloque"><div class="cab"><h3 class="sec">Canal por canal</h3><span class="apunte">últimos 6 meses, con la desviación de las 4 últimas semanas</span></div>
      <div class="pad"><div class="multi">${r.canales.map(c => { const k = r.id + '|' + c, d = desvVentana(k, HOY - 27, HOY); return `<div class="mini"><span class="mt"><span>${esc(c)}</span>${d == null ? '' : delta(d, pctAbs(d))}</span>${mini({ ...serieClave(k, r), ini: HOY - 180, fin: HOY, zonas: todas.filter(a => a.k === k).map(a => zonaDe(a)) })}</div>`; }).join('')}</div></div></section>
    <section class="bloque"><div class="cab"><h3 class="sec">Historial de alertas</h3></div><div class="pad">${mias.length ? `<div style="overflow-x:auto"><table><thead><tr><th>Empezó</th><th>Alerta</th><th>Tipo</th><th class="num">Diferencia</th><th>Prioridad</th></tr></thead><tbody>
      ${mias.map(a => `<tr class="clic" data-ir="a-${a.alerta_id}"><td style="white-space:nowrap">${fLarga(Math.max(a.t0, 0))}</td><td>${esc(a.titulo)}</td><td>${esc(a.tipo_negocio)}</td><td class="num">${eurS(a.impacto_eur)}</td><td style="white-space:nowrap">${prio(a)} ${a.prioridad}</td></tr>`).join('')}</tbody></table></div>` : '<div class="vacio"><b>Sin alertas en el periodo cargado</b>Este restaurante se ha comportado dentro de lo habitual.</div>'}</div></section></div>`;
  pintarGrafRest();
  if (r.lat != null) mapa($('#mapa-loc'), { foco: r.id, sinLeyenda: true, aspecto: 1.7 }); else $('#mapa-loc').remove();
}
function pintarGrafRest() {
  const r = REST.get(E.rest), k = r.id + '|TOTAL';
  grafico($('#graf'), { ...serieClave(k, r), ini: E.rangoR ? HOY - E.rangoR : 0, fin: HOY, zonas: PRINC.filter(a => a.restaurante_id === r.id).map(a => zonaDe(a, a.k === k)), alto: 280, trazar: E.trazar });
  E.trazar = false;
}

/* ------------------------------------------------------------------ vista: informe semanal */
const dosFrases = t => { const m = String(t).match(/^(.*?[.!?])\s+(.*?[.!?])(\s|$)/); return m ? m[1] + ' ' + m[2] : t; };
function datosInforme() {
  const ini = HOY - 6, vivo = a => a.tipo_alerta !== 'recuperacion';
  const activas = PRINC.filter(a => a.t1 >= ini && vivo(a)), nuevas = activas.filter(a => a.td >= ini);
  const propias = activas.filter(a => a.tipo_alerta !== 'mercado');
  const top = propias.slice().sort((a, b) => (b.estado === 'abierta') - (a.estado === 'abierta') || b.score - a.score).slice(0, 5);
  const caidas = propias.filter(a => a.direccion === 'caída'), suma = caidas.reduce((x, a) => x + a.impacto_eur, 0);
  const grupos = new Map();
  propias.forEach(a => { const k = `${a.marca}, ${PAIS[a.pais] || a.pais}`, g = grupos.get(k) || grupos.set(k, { n: 0, r: new Set(), c: 0, ab: 0 }).get(k); g.n++; g.r.add(a.restaurante_id); if (a.direccion === 'caída') g.c += a.impacto_eur; if (a.estado === 'abierta') g.ab++; });
  const resumen = activas.length
    ? `Esta semana hay ${plural(activas.length, 'alerta activa', 'alertas activas')} en ${plural(new Set(propias.map(a => a.restaurante_id)).size, 'restaurante', 'restaurantes')}; ${nuevas.length === 1 ? 'una es nueva' : nuevas.length + ' son nuevas'} y ${ABIERTAS.length === 1 ? 'una sigue abierta' : ABIERTAS.length + ' siguen abiertas'}. Las caídas en curso acumulan ${eur(suma)} frente a lo habitual.`
    : 'Semana tranquila: no hay alertas activas. La red se ha comportado dentro de lo habitual.';
  return { ini, activas, nuevas, top, suma, grupos: [...grupos.entries()].sort((a, b) => a[1].c - b[1].c), resumen, mercado: activas.filter(a => a.tipo_alerta === 'mercado') };
}
function textoInforme() {
  const I = datosInforme(), L = [`VIGÍA. Informe de la semana del ${fLarga(I.ini)} al ${fLarga(HOY)}`, '', I.resumen, ''];
  if (I.top.length) L.push('PRIORIDADES', ...I.top.flatMap((a, i) => [`${i + 1}. ${a.titulo} (${eur(a.impacto_eur)}, prioridad ${a.prioridad.toLowerCase()})`, `   Qué revisar: ${a.recomendacion}`]), '');
  if (I.mercado.length) L.push('MERCADO', ...I.mercado.map(a => `- ${a.titulo} (${eur(a.impacto_eur)})`), '');
  if (I.grupos.length) L.push('POR MARCA Y PAÍS', ...I.grupos.map(([k, g]) => `- ${k}: ${plural(g.n, 'alerta', 'alertas')} en ${plural(g.r.size, 'restaurante', 'restaurantes')}, caídas ${eur(g.c)}`));
  return L.join('\n');
}
function vistaInforme(v) {
  const I = datosInforme();
  v.innerHTML = `<article class="informe">
    <header><div><h2>Informe de la semana</h2><p>Del ${fLarga(I.ini)} al ${fLarga(HOY)}. ${D.restaurantes.length} restaurantes.${D.sinteticos ? ' Datos sintéticos de demostración.' : ''}</p></div>
      <div class="no-imprimir" style="display:flex;gap:8px;flex:none"><button class="btn" id="inf-copiar" type="button">Copiar como texto</button><button class="btn" id="inf-imprimir" type="button">Imprimir</button></div></header>
    <p class="lead">${esc(I.resumen)}</p>
    ${I.top.length ? `<h3>Las ${I.top.length === 1 ? 'prioridad' : I.top.length + ' prioridades'} de la semana</h3>
      ${I.top.map((a, i) => `<div class="item"><span class="n">${i + 1}</span><h4><button class="enlace" data-ir="a-${a.alerta_id}" style="font-weight:700;text-align:left">${esc(a.titulo)}</button></h4>
        <div><p>${esc(dosFrases(a.explicacion))}</p><p><b>Qué revisar.</b> ${esc(a.recomendacion)}</p></div>
        <div class="g"><span>${eur(a.impacto_eur)}</span>${mini({ ...serieDe(a), ini: Math.max(a.t0, 0) - 42, fin: Math.min(a.t1 + 7, HOY), zonas: [zonaDe(a)] }, 200, 54)}</div></div>`).join('')}` : ''}
    ${I.mercado.length ? `<h3>Movimientos de todo el mercado</h3><p style="color:var(--tinta-2);max-width:66ch">No son de un local concreto: conviene buscar la causa común.</p><ul style="margin-top:8px">${I.mercado.map(a => `<li style="padding:8px 0;border-top:1px solid var(--linea)">${esc(a.titulo)} <b>(${eur(a.impacto_eur)})</b></li>`).join('')}</ul>` : ''}
    ${I.grupos.length ? `<h3>Por marca y país</h3><div style="overflow-x:auto"><table><thead><tr><th>Marca y país</th><th class="num">Alertas activas</th><th class="num">Abiertas</th><th class="num">Restaurantes</th><th class="num">Caídas acumuladas</th></tr></thead><tbody>
      ${I.grupos.map(([k, g]) => `<tr><td>${esc(k)}</td><td class="num">${g.n}</td><td class="num">${g.ab}</td><td class="num">${g.r.size}</td><td class="num">${eur(g.c)}</td></tr>`).join('')}</tbody></table></div>` : ''}
    <p class="pie">Generado por Vigía a partir de la tabla de alertas. Las cifras comparan lo vendido con lo habitual de cada restaurante y canal, descontando calendario y mercado. Las causas no se conocen: «qué revisar» son hipótesis.</p></article>`;
}

/* ------------------------------------------------------------------ vista: método */
function vistaMetodo(v) {
  const M = D.metricas, U = D.umbrales, p = x => Math.round(x * 100) + ' %';
  const barra = (t, val, txt) => `<span>${t}</span><span class="pista"><i style="width:${Math.round(val * 100)}%"></i></span><span>${txt}</span>`;
  let calidad;
  if (M) {
    const fam = { puntual: 'Días atípicos', cambios: 'Cambios de nivel y tendencia', mercado: 'Mercado' }, tk = M.top_k || {}, te = M.por_tipo_evento || {};
    calidad = `${D.sinteticos ? '<p class="aviso-sint">Medido contra las ' + M.n_eventos + ' anomalías inyectadas en datos sintéticos generados por el propio proyecto. No predice el resultado con datos reales.</p>' : ''}
      <div class="pad"><div class="med">${barra('Precisión', M.global.precision, p(M.global.precision))}${barra('Cobertura', M.global.recall, p(M.global.recall))}${barra('F1', M.global.f1, M.global.f1.toFixed(2).replace('.', ','))}</div>
      <p class="apunte" style="margin:6px 0 16px">Precisión: de cada 100 alertas, cuántas eran reales. Cobertura: de cada 100 anomalías reales, cuántas se avisaron.</p>
      <h3 class="sub">F1 por tipo de alerta</h3><div class="med">${Object.entries(M.por_familia).map(([k, x]) => barra(fam[k] || k, x.f1, x.f1.toFixed(2).replace('.', ','))).join('')}</div>
      <h3 class="sub">Aciertos entre las primeras alertas del ranking</h3><div class="med">${Object.entries(tk).map(([k, x]) => barra('Primeras ' + k, x.precision_at_k, p(x.precision_at_k))).join('')}</div>
      <h3 class="sub">Días hasta el aviso</h3><p style="font-size:14px;margin-top:4px">${['cambio_nivel', 'cambio_tendencia'].filter(k => te[k]?.retraso_mediano_dias != null).map(k => `${k === 'cambio_nivel' ? 'Cambio de nivel' : 'Cambio de tendencia'}: ${te[k].retraso_mediano_dias} días (mediana)`).join('. ')}.</p></div>`;
  } else calidad = '<div class="vacio"><b>Este conjunto de datos no trae anomalías etiquetadas</b>La calidad se valida revisando con negocio las primeras alertas del ranking y usando las valoraciones de cada alerta.</div>';
  const nVal = Object.keys(VAL).length, nUtil = Object.values(VAL).filter(x => x === 'util').length;
  v.innerHTML = `<div class="metodo">
    <section class="bloque"><div class="cab"><h2 class="sec">Cómo decide Vigía</h2></div><ol class="capas">
      <li><b>Calcula lo habitual de cada restaurante y canal</b><span>La mediana de los mismos días de la semana anteriores. Un sábado se compara con sábados.</span></li>
      <li><b>Descuenta el calendario</b><span>Festivos, vacaciones escolares, eventos y campañas tienen su efecto normal. No generan alerta por sí solos.</span></li>
      <li><b>Descuenta lo que le pasa a todos</b><span>Si todo el país cae el mismo día, es una alerta de mercado y no una por restaurante.</span></li>
      <li><b>Mide cuánto se sale de lo normal</b><span>Cada local tiene su propia variación. Un ${U.desviacion_min_pct.toFixed(0)} % es mucho en uno estable y poco en uno irregular.</span></li>
      <li><b>Distingue un mal día de un cambio</b><span>Un día atípico, un salto que se mantiene, o una deriva lenta que solo se ve sumando semanas.</span></li>
      <li><b>Ordena por lo que importa</b><span>Euros en juego (${p(U.peso_impacto)}), cuánto se sale de lo normal (${p(U.peso_severidad)}) y duración (${p(U.peso_persistencia)}).</span></li></ol></section>
    <section class="bloque"><div class="cab"><h2 class="sec">Cuánto acierta</h2></div>${calidad}</section>
    <section class="bloque"><div class="cab"><h2 class="sec">Efecto habitual del calendario sobre las ventas</h2></div><div class="pad" style="overflow-x:auto"><table><thead><tr><th>Canal</th><th class="num">Festivo</th><th class="num">No lectivo</th><th class="num">Evento</th><th class="num">Campaña</th></tr></thead><tbody>
      ${Object.entries(D.efectos).map(([c, e]) => `<tr><td>${c === 'TOTAL' ? 'Todo el restaurante' : esc(c)}</td>${['festivo', 'no_lectivo', 'evento', 'campania'].map(k => `<td class="num">${pct(e[k])}</td>`).join('')}</tr>`).join('')}</tbody></table>
      <p class="apunte" style="margin-top:8px">Estimado con los propios datos. Es lo que Vigía descuenta antes de decidir si un día es raro.</p></div></section>
    <section class="bloque"><div class="cab"><h2 class="sec">Tus valoraciones</h2></div><div class="pad"><p style="font-size:14px">${nVal ? `Has valorado ${plural(nVal, 'alerta', 'alertas')}; ${nUtil} como útiles.` : 'Todavía no has valorado ninguna alerta.'} Cada valoración sirve para ajustar los umbrales por marca y canal.</p>
      <table style="margin-top:10px"><tbody><tr><td>Un día cuenta como atípico a partir de</td><td class="num">${U.desviacion_min_pct.toFixed(0)} % de desviación</td></tr><tr><td>Un cambio sostenido, a partir de</td><td class="num">${U.cambio_min_pct.toFixed(0)} % durante ${U.persistencia_min_dias} días</td></tr><tr><td>Un cambio pasa a ser lo normal a los</td><td class="num">${U.max_dias_cambio} días</td></tr><tr><td>Prioridad alta desde</td><td class="num">${U.umbral_alta} puntos</td></tr></tbody></table></div></section>
    <section class="bloque"><div class="cab"><h2 class="sec">Vocabulario</h2></div><dl class="glos">
      <dt>Lo habitual</dt><dd>Lo que ese restaurante y canal suele vender ese día, ya ajustado por calendario y mercado.</dd>
      <dt>Día atípico</dt><dd>Uno o pocos días muy lejos de lo habitual.</dd>
      <dt>Cambio de nivel</dt><dd>Las ventas saltan a otro nivel y se quedan ahí.</dd>
      <dt>Cambio de tendencia</dt><dd>Las ventas se alejan poco a poco, semana tras semana.</dd>
      <dt>Palanca</dt><dd>Si el cambio viene de que entran menos clientes (tickets) o de que gastan menos (ticket medio).</dd>
      <dt>Confianza</dt><dd>Cuánto se puede descartar que sea ruido: duración, coincidencia de dos métodos y cercanía a festivos.</dd></dl></section></div>`;
}

/* ------------------------------------------------------------------ copilot */
function seleccionar(q0) {
  const q = norm(q0); let xs = PRINC;
  const m = q.match(/\ba\d{5}\b/); if (m && POR_ID.has(m[0].toUpperCase())) return [POR_ID.get(m[0].toUpperCase())];
  for (const campo of ['restaurante', 'restaurante_id', 'provincia', 'marca', 'zona']) {
    const vals = [...new Set(xs.map(a => a[campo]).filter(x => x && String(x).length >= 3 && q.includes(norm(x))))];
    if (vals.length) xs = xs.filter(a => vals.includes(a[campo]));
  }
  if (q.includes('burger') || /\bbk\b/.test(q)) xs = xs.filter(a => a.marca === 'Burger King');
  const canales = [...new Set(xs.map(a => a.canal))].filter(c => c !== 'Todos los canales' && q.includes(norm(c)));
  if (canales.length) xs = xs.filter(a => canales.includes(a.canal));
  for (const [p, k] of [['ES', 'espana'], ['PT', 'portugal'], ['IT', 'italia']]) if (q.includes(k)) xs = xs.filter(a => a.pais === p);
  if (['abiert', 'ahora', 'activa', 'sigue', 'en curso'].some(k => q.includes(k)) && xs.some(a => a.estado === 'abierta')) xs = xs.filter(a => a.estado === 'abierta');
  if (['caida', 'caen', 'cae ', 'baja', 'pierd', 'peor'].some(k => q.includes(k))) xs = xs.filter(a => a.direccion === 'caída');
  else if (['subida', 'suben', 'sube ', 'crec', 'mejor'].some(k => q.includes(k))) xs = xs.filter(a => a.direccion === 'subida');
  if (q.includes('tendencia') || q.includes('gradual') || q.includes('poco a poco')) xs = xs.filter(a => a.tipo_alerta === 'cambio_tendencia');
  else if (q.includes('nivel') || q.includes('sostenid')) xs = xs.filter(a => ['cambio_nivel', 'cambio_tendencia'].includes(a.tipo_alerta));
  else if (q.includes('mercado') || q.includes('general')) xs = xs.filter(a => a.tipo_alerta === 'mercado');
  else if (q.includes('puntual') || q.includes('atipic')) xs = xs.filter(a => a.tipo_alerta === 'puntual');
  const hasta = HOY, d = q.match(/ultim[oa]s? (\d+) dias/);
  let dias = d ? +d[1] : q.includes('semana') ? 14 : ['reciente', 'primero', 'hoy'].some(k => q.includes(k)) ? 30 : null;
  if (['historico', 'todo el periodo', 'siempre'].some(k => q.includes(k))) dias = 0;
  if (dias == null) dias = xs.some(a => a.t1 >= hasta - 90) ? 90 : 0;
  if (dias) xs = xs.filter(a => a.t1 >= hasta - dias);
  const out = xs.slice().sort((a, b) => b.score - a.score).slice(0, 12); out.dias = dias;
  return out;
}
function responderLocal(q) {
  const sel = seleccionar(q);
  if (!sel.length) return { texto: 'No hay alertas que encajen con esa pregunta. Prueba a nombrar un restaurante, un canal, un país o un tipo de alerta.', origen: 'plantilla', alertas: [] };
  if (sel.length === 1) { const a = sel[0]; return { texto: `${a.alerta_id}, prioridad ${a.prioridad.toLowerCase()}. ${a.explicacion}\n\nQué revisar: ${a.recomendacion}`, origen: 'plantilla', alertas: [a.alerta_id] }; }
  const lin = [`${sel.dias ? 'En los últimos ' + sel.dias + ' días' : 'En todo el periodo cargado'} hay ${sel.length} alertas que encajan; juntas suman ${eur(sel.reduce((s, a) => s + a.impacto_eur, 0))} frente a lo habitual.`, ''];
  sel.slice(0, 5).forEach((a, i) => lin.push(`${i + 1}. ${a.alerta_id} (prioridad ${a.prioridad.toLowerCase()}). ${a.titulo}: ${eur(a.impacto_eur)}`));
  if (sel.length > 5) lin.push(`Hay ${sel.length - 5} más en la lista de alertas.`);
  lin.push('', `Por dónde empezar (${sel[0].alerta_id}): ${sel[0].recomendacion}`);
  return { texto: lin.join('\n'), origen: 'plantilla', alertas: sel.map(a => a.alerta_id) };
}
const tarjetas = m => { const ids = (m.alertas || []).filter(id => POR_ID.has(id)).slice(0, 3); return ids.length > 1 || (ids.length === 1 && !m.texto.includes('Qué revisar')) ? `<div class="msg-cards">${ids.map(id => { const a = POR_ID.get(id); return `<button type="button" data-ir="a-${id}"><b>${esc(a.titulo)}</b><span class="s">${mini({ ...serieDe(a), ini: Math.max(a.t0, 0) - 35, fin: Math.min(a.t1 + 7, HOY), zonas: [zonaDe(a)] }, 84, 34)}</span><small>${eur(a.impacto_eur)}, ${duracion(a)}</small></button>`; }).join('')}</div>` : ''; };
function escribir(m) {
  const el = $$('#chat .msg.bot').at(-1); if (!el) return;
  const fin = () => { m.nuevo = false; pintarChat(); };
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return fin();
  const completo = m.texto, paso = Math.max(6, Math.ceil(completo.length / 26)); let n = 0;
  el.textContent = '';
  const t = setInterval(() => { n += paso; el.textContent = completo.slice(0, n); $('#chat').scrollTop = $('#chat').scrollHeight; if (n >= completo.length || !el.isConnected) { clearInterval(t); if (el.isConnected) fin(); else m.nuevo = false; } }, 16);
}
function pintarChat() {
  const c = $('#chat');
  c.innerHTML = E.chat.length ? E.chat.map(m => {
    if (m.rol === 'yo') return `<div class="msg yo">${esc(m.texto)}</div>`;
    if (m.espera) return '<div class="msg bot espera">Consultando la tabla de alertas</div>';
    const txt = esc(m.texto).replace(/\bA\d{5}\b/g, id => POR_ID.has(id) ? `<button class="aid" data-ir="a-${id}">${id}</button>` : id);
    const usadas = m.origen === 'ia' ? (m.alertas || []).filter(id => !m.texto.includes(id)).slice(0, 6) : [];
    return `<div class="msg bot">${txt}${usadas.length ? `<span class="usadas">${usadas.map(id => `<button class="chip accion" data-ir="a-${id}">${id}</button>`).join('')}</span>` : ''}<span class="origen">${m.origen === 'ia' ? 'Redactado con IA generativa. Cada cifra se ha comprobado contra la tabla de alertas.' : 'Respuesta estándar a partir de la tabla de alertas, sin IA generativa.'}${m.aviso ? ' ' + esc(m.aviso) : ''}</span></div>` + (m.nuevo ? '' : tarjetas(m));
  }).join('') : '<div class="msg bot">Pregúntame por un restaurante, un canal, un país o un periodo. Respondo solo con lo que hay en la tabla de alertas: no calculo cifras nuevas ni afirmo causas.</div>';
  c.scrollTop = c.scrollHeight;
  const a = E.vista === 'alertas' && POR_ID.get(E.alerta);
  const sug = ['¿Qué tengo que mirar primero esta semana?', '¿Qué pasa con Delivery en España?', '¿Quién pierde ventas poco a poco?', 'Resume las alertas abiertas'];
  if (a) sug.unshift(`Explícame la alerta ${a.alerta_id}`);
  $('#sugerencias').innerHTML = sug.slice(0, 4).map(s => `<button type="button">${esc(s)}</button>`).join('');
}
async function preguntar(q) {
  q = q.trim(); if (!q) return;
  E.chat.push({ rol: 'yo', texto: q }, { rol: 'bot', espera: true }); pintarChat();
  let r;
  if (E.servidor) {
    try { const res = await fetch('/api/copilot', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ pregunta: q }) }); r = await res.json(); if (!res.ok || !r.texto) throw new Error(r.error || 'respuesta vacía'); }
    catch { r = { ...responderLocal(q), aviso: 'No se pudo contactar con el servidor.' }; }
  } else r = responderLocal(q);
  E.chat.pop(); const m = { rol: 'bot', ...r, nuevo: true }; E.chat.push(m); pintarChat(); escribir(m);
}
function abrirCopilot(abrir = true) {
  $('#copilot').hidden = !abrir; $('#app').classList.toggle('con-copilot', abrir);
  if (abrir) { pintarChat(); $('#copilot-entrada').focus(); }
  dispatchEvent(new Event('resize'));
}
function modoCopilot() {
  $('#copilot-modo').textContent = E.ia ? `IA generativa${E.modelo ? ' (' + E.modelo + ')' : ''}. Cada cifra se comprueba contra la tabla de alertas.`
    : E.servidor ? 'Servidor activo, IA generativa sin configurar. Respuestas estándar a partir de la tabla de alertas.'
      : 'Respuestas estándar a partir de la tabla de alertas. La IA generativa se activa arrancando el servidor de Vigía.';
}

/* ------------------------------------------------------------------ buscador */
function buscar(q) {
  const n = norm(q).trim(), out = [];
  if (!n) { ABIERTAS.slice(0, 6).forEach(a => out.push({ h: 'a-' + a.alerta_id, t: a.titulo, s: 'alerta abierta' })); return out; }
  D.restaurantes.forEach(r => { if (norm(r.nombre + ' ' + r.provincia + ' ' + r.id + ' ' + r.marca).includes(n)) out.push({ h: 'r-' + r.id, t: r.nombre, s: `${r.marca}, ${r.provincia}` }); });
  PRINC.forEach(a => { if (norm(a.alerta_id + ' ' + a.titulo).includes(n)) out.push({ h: 'a-' + a.alerta_id, t: a.titulo, s: a.alerta_id }); });
  return out.slice(0, 12);
}
function pintarPaleta() {
  const xs = buscar($('#paleta-entrada').value);
  $('#paleta-lista').innerHTML = xs.length ? xs.map((x, i) => `<li role="option" data-ir="${x.h}" aria-selected="${i === 0}"><span>${esc(x.t)}</span><small>${esc(x.s)}</small></li>`).join('') : '<li class="nada">Nada con ese nombre. Prueba con una provincia o un número de alerta.</li>';
}

/* ------------------------------------------------------------------ tema */
const temaActual = () => document.documentElement.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
function pintarTema() { $('#btn-tema').innerHTML = `<svg viewBox="0 0 20 20" width="14" height="14" aria-hidden="true"><path d="M10 2.5a7.5 7.5 0 1 0 7.5 7.5A6 6 0 0 1 10 2.5z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/></svg>${temaActual() === 'dark' ? 'Tema claro' : 'Tema oscuro'}`; }

/* ------------------------------------------------------------------ eventos */
document.addEventListener('click', ev => {
  const t = ev.target;
  const irA = t.closest('[data-ir]');
  if (irA) { if ($('#paleta').open) $('#paleta').close(); if (innerWidth < 1380 && t.closest('.copilot')) abrirCopilot(false); ir(irA.dataset.ir); return; }
  const fila = t.closest('.fila[data-al]');
  if (fila) { E.alerta = fila.dataset.al; E.rango = 'episodio'; $$('.fila').forEach(f => f.setAttribute('aria-current', f.dataset.al === E.alerta)); detalleAlerta(); history.replaceState(null, '', '#a-' + E.alerta); if ($('#vista').clientWidth < 916) $('#detalle').scrollIntoView({ behavior: 'smooth', block: 'start' }); if (!$('#copilot').hidden) pintarChat(); return; }
  const sb = t.closest('.seg button');
  if (sb) {
    const id = sb.parentElement.dataset.seg, val = sb.dataset.v;
    if (id === 'rango') { E.rango = val; $$('button', sb.parentElement).forEach(b => b.setAttribute('aria-pressed', b === sb)); pintarGrafAlerta(POR_ID.get(E.alerta)); }
    else if (id === 'rangoR') { E.rangoR = +val; $$('button', sb.parentElement).forEach(b => b.setAttribute('aria-pressed', b === sb)); pintarGrafRest(); }
    else if (id === 'semanas') { E.red.semanas = +val; pintar(); }
    else if (id === 'grupo') { E.red.grupo = val; pintar(); }
    else if (id === 'modo') { E.red.modo = val; pintar(); }
    else { E.f[id] = id === 'periodo' ? +val : val; pintar(); }
    return;
  }
  const con = t.closest('[data-conmuta]'); if (con) { E.f[con.dataset.conmuta] = !E.f[con.dataset.conmuta]; pintar(); return; }
  const val = t.closest('[data-val]');
  if (val) {
    const v = VAL[E.alerta] === val.dataset.val ? '' : val.dataset.val;
    if (v) VAL[E.alerta] = v; else delete VAL[E.alerta];
    guardar('vigia-valoraciones', VAL);
    if (E.servidor) fetch('/api/feedback', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ alerta_id: E.alerta, valor: v }) }).catch(() => {});
    $$('[data-val]').forEach(b => b.setAttribute('aria-pressed', VAL[E.alerta] === b.dataset.val));
    const f = $(`.fila[data-al="${E.alerta}"]`); if (f) f.outerHTML = filaAlerta(POR_ID.get(E.alerta));
    return;
  }
  if (t.closest('#btn-preg')) { abrirCopilot(true); preguntar(`Explícame la alerta ${E.alerta}`); return; }
  if (t.closest('#btn-ia')) {
    const b = t.closest('#btn-ia'), id = E.alerta; b.textContent = 'Redactando…'; b.disabled = true;
    fetch('/api/explicar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ alerta_id: id }) }).then(r => r.json()).then(r => {
      if (id !== E.alerta) return;
      if (r.origen === 'ia') { $('#d-texto').textContent = r.texto; b.parentElement.textContent = 'Redactado con IA generativa. Cada cifra se ha comprobado contra la tabla de alertas.'; }
      else b.parentElement.textContent = r.aviso || 'La IA no está disponible; se mantiene la explicación estándar.';
    }).catch(() => { b.parentElement.textContent = 'No se pudo contactar con el servidor; se mantiene la explicación estándar.'; });
    return;
  }
  const sug = t.closest('.sugerencias button'); if (sug) { preguntar(sug.textContent); return; }
  if (t.closest('#btn-pesos')) { E.verPesos = !E.verPesos; pintar(); return; }
  if (t.closest('#pesos-reset')) { E.pesos = { ...PESO0 }; aplicarPesos(E.pesos); guardar('vigia-pesos', null); pintar(); return; }
  if (t.closest('#inf-copiar')) { const b = t.closest('#inf-copiar'); navigator.clipboard.writeText(textoInforme()).then(() => { b.textContent = 'Copiado'; }, () => { b.textContent = 'No se pudo copiar'; }); setTimeout(() => { b.textContent = 'Copiar como texto'; }, 2200); return; }
  if (t.closest('#inf-imprimir')) { try { window.print(); } catch { t.closest('#inf-imprimir').textContent = 'Usa Ctrl P'; } return; }
});
document.addEventListener('input', ev => {
  const r = ev.target.closest('input[data-peso]'); if (!r) return;
  E.pesos[r.dataset.peso] = +r.value / 100;
  const tot = E.pesos.i + E.pesos.s + E.pesos.p || 1;
  ['i', 's', 'p'].forEach(k => { $('#out-' + k).textContent = Math.round(E.pesos[k] / tot * 100) + ' %'; });
  aplicarPesos(E.pesos); guardar('vigia-pesos', E.pesos);
  const xs = filtradas(); $('#filas').innerHTML = xs.map(filaAlerta).join('');
});
document.addEventListener('change', ev => {
  const s = ev.target.closest('select[data-f]'); if (s) { E.f[s.dataset.f] = s.value; pintar(); return; }
  const r = ev.target.closest('select[data-red]'); if (r) { E.red.orden = r.value; pintar(); return; }
  if (ev.target.closest('input[data-peso]')) { pintarNav(); detalleAlerta(); }
});
$('#btn-copilot').addEventListener('click', () => abrirCopilot($('#copilot').hidden));
$('#copilot-cerrar').addEventListener('click', () => abrirCopilot(false));
$('#copilot-form').addEventListener('submit', ev => { ev.preventDefault(); const e = $('#copilot-entrada'); preguntar(e.value); e.value = ''; e.style.height = ''; });
$('#copilot-entrada').addEventListener('keydown', ev => { if (ev.key === 'Enter' && !ev.shiftKey) { ev.preventDefault(); $('#copilot-form').requestSubmit(); } });
$('#copilot-entrada').addEventListener('input', ev => { ev.target.style.height = ''; ev.target.style.height = Math.min(ev.target.scrollHeight, 120) + 'px'; });
$('#btn-tema').addEventListener('click', () => { const t = temaActual() === 'dark' ? 'light' : 'dark'; document.documentElement.dataset.theme = t; guardar('vigia-tema', t); pintarTema(); });
const abrirPaleta = () => { const p = $('#paleta'); if (!p.open) { p.showModal(); $('#paleta-entrada').value = ''; pintarPaleta(); } };
$('#btn-buscar').addEventListener('click', abrirPaleta);
$('#paleta-entrada').addEventListener('input', pintarPaleta);
$('#paleta').addEventListener('click', ev => { if (ev.target === $('#paleta')) $('#paleta').close(); });
$('#paleta-entrada').addEventListener('keydown', ev => {
  const items = $$('#paleta-lista li[data-ir]'), i = items.findIndex(x => x.getAttribute('aria-selected') === 'true');
  if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') { ev.preventDefault(); if (!items.length) return; const j = (i + (ev.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length; items.forEach((x, k) => x.setAttribute('aria-selected', k === j)); items[j].scrollIntoView({ block: 'nearest' }); }
  else if (ev.key === 'Enter' && items[i]) { ev.preventDefault(); $('#paleta').close(); ir(items[i].dataset.ir); }
});
document.addEventListener('keydown', ev => {
  if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === 'k') { ev.preventDefault(); abrirPaleta(); return; }
  if (ev.key === 'Escape' && !$('#copilot').hidden && !$('#paleta').open) { abrirCopilot(false); return; }
  if (E.vista === 'alertas' && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName) && ['j', 'k', 'ArrowDown', 'ArrowUp'].includes(ev.key) && !$('#paleta').open) {
    const fs = $$('.fila[data-al]'), i = fs.findIndex(f => f.dataset.al === E.alerta), j = clamp(i + (ev.key === 'j' || ev.key === 'ArrowDown' ? 1 : -1), 0, fs.length - 1);
    if (fs[j] && j !== i) { ev.preventDefault(); fs[j].click(); fs[j].scrollIntoView({ block: 'nearest' }); }
  }
});
addEventListener('hashchange', pintar);
let tRed; addEventListener('resize', () => { clearTimeout(tRed); tRed = setTimeout(() => { if (E.vista === 'alertas' && POR_ID.get(E.alerta) && $('#graf')) pintarGrafAlerta(POR_ID.get(E.alerta)); else if (E.vista === 'rest') pintarGrafRest(); }, 150); });
document.addEventListener('scroll', sinTip, true);

/* ------------------------------------------------------------------ arranque */
const t0 = guardado('vigia-tema', null); if (t0) document.documentElement.dataset.theme = t0;
$('#rail-datos').innerHTML = `<b>${D.restaurantes.length} restaurantes</b><br>Datos hasta el ${fLarga(HOY)}${D.sinteticos ? '<br><span class="sint">Datos sintéticos</span>' : ''}`;
pintarTema(); modoCopilot(); pintar();
if (location.protocol.startsWith('http')) fetch('/api/estado').then(r => r.ok ? r.json() : null).then(s => {
  if (!s || !s.servidor) return;
  E.servidor = true; E.ia = !!s.ia; E.modelo = s.modelo || ''; modoCopilot();
  if (E.ia && E.vista === 'alertas') detalleAlerta();
}).catch(() => {});
})();
