/* Vigía · front Cristal. core (datos, gráficos, panel, bot) + kit (comportamiento) + composición */
/* ============================================================ Vigía · núcleo común de los prototipos
   Datos reales (sintéticos) de outputs/vigia_app.html. Sin dependencias.
   Cada app define su propia estructura y estilo y usa estas piezas. */
'use strict';
const D = window.__VIGIA__;
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const MOV = !matchMedia('(prefers-reduced-motion: reduce)').matches;
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])).replace(/(\d) (?=%|€|k€|M€)/g, '$1 ');
const sinTilde = s => String(s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');

/* ---------------------------------------------------------------- formato */
const sep = n => Math.round(Math.abs(n)).toString().replace(/\B(?=(\d{3})+(?!\d))/g, IDI === 'en' ? ',' : '.');
const dec = (v, d) => IDI === 'en' ? v.toFixed(d) : v.toFixed(d).replace('.', ',');
const eur = (v, signo) => v == null ? '—' : (v < 0 ? '−' : signo && v > 0 ? '+' : '') + (IDI === 'en' ? '€' + sep(v) : sep(v) + ' €');
const eurK = v => { if (v == null) return '—'; const a = Math.abs(v), en = IDI === 'en', s = a >= 1e6 ? dec(a / 1e6, 1) + (en ? 'M' : ' M€') : a >= 1e3 ? Math.round(a / 1e3) + (en ? 'k' : ' k€') : Math.round(a) + (en ? '' : ' €'); return (v < 0 ? '−' : '+') + (en ? '€' + s : s); };
const pct = (v, d = 1) => v == null ? '—' : (v < 0 ? '−' : v > 0 ? '+' : '') + dec(Math.abs(v), d) + (IDI === 'en' ? '%' : ' %');
const coma = (v, d = 2) => dec(v ?? 0, d);
const F0 = Date.parse(D.f0 + 'T00:00:00Z');
const MES = FECHAS_I18N.es.mes.slice();
const MESL = FECHAS_I18N.es.mesl.slice();
const DSEM = FECHAS_I18N.es.dsem.slice();
const dt = i => new Date(F0 + i * 864e5);
const fecha = (i, largo) => { const d = dt(i); return d.getUTCDate() + ' ' + (largo ? FECHAS_I18N[IDI].de + MESL[d.getUTCMonth()] : MES[d.getUTCMonth()]); };
const mes = i => MES[dt(i).getUTCMonth()];
const TIPO = { cambio_nivel: 'Cambio de nivel', cambio_tendencia: 'Cambio de tendencia', puntual: 'Día atípico', mercado: 'Movimiento de mercado', vuelta: 'Vuelta a la normalidad', recuperacion: 'Recuperación' };
const tipoTxt = x => TIPO[x] || x;
const MARCA = { 'Burger King': 'BK', Popeyes: 'PLK', 'Tim Hortons': 'TH' }, MARCA_N = { BK: 'Burger King', PLK: 'Popeyes', TH: 'Tim Hortons' };
const PAIS = { ES: 'España', PT: 'Portugal', IT: 'Italia' };
const colImp = v => v < 0 ? 'var(--baja)' : 'var(--pos)';

/* ---------------------------------------------------------------- estado común */
const E = { w: { wi: 50, ws: 30, wp: 20 }, planes: {}, tareas: [], hechas: new Set(), valor: {}, escritas: new Set(), dibujadas: new Set(), sonido: false, sel: null, filtro: {}, cp: [] };

/* ---------------------------------------------------------------- datos derivados */
const TOP = D.top.filter(a => D.win[a.alerta_id]);
const POR_ID = new Map(TOP.map(a => [a.alerta_id, a]));
const REST = new Map(D.rest.map(r => [r.id, r]));
const ABIERTAS = TOP.filter(a => a.estado === 'abierta').sort((a, b) => b.score - a.score);
const nombreR = rid => rid === '*' ? 'Toda la red (mercado)' : (REST.get(rid) || {}).n || rid;
const red4 = D.sem.slice(-4).reduce((x, y) => x + y, 0) / 4;
const caidasAb = ABIERTAS.filter(a => a.impacto_eur < 0);
const sumCaidas = caidasAb.reduce((x, a) => x + a.impacto_eur, 0);
const ritmoCaidas = caidasAb.reduce((x, a) => x + (a.impacto_proyectado_4s_eur || 0), 0) / 4;
const n30 = D.todas.filter(x => x[4] >= D.hoy - 29).length;
const VB = D.mapa.vb, PX = r => [VB[0] + r.x / 100 * VB[2], VB[1] + r.y / 100 * VB[3]];

/* En cambios de nivel o tendencia, «lo habitual» dentro del episodio es el nivel previo al cambio */
const SERIES = new Map();
function serie(a) {
  if (SERIES.has(a.alerta_id)) return SERIES.get(a.alerta_id);
  const W = D.win[a.alerta_id]; if (!W) return null;
  let S = W;
  if (/cambio_/.test(a.tipo_alerta)) {
    const t0 = a.t0 - W.i0, t1 = a.t1 - W.i0, e = W.e.slice();
    for (let i = Math.max(0, t0); i <= Math.min(e.length - 1, t1); i++) {
      const xs = []; for (let k = 1; xs.length < 4 && i - 7 * k >= 0; k++) { const j = i - 7 * k; if (j < t0 && W.r[j] != null) xs.push(W.r[j]); }
      if (xs.length) e[i] = xs.reduce((x, y) => x + y, 0) / xs.length;
    }
    S = { ...W, e };
  }
  SERIES.set(a.alerta_id, S); return S;
}
const suave = (arr, k = 3) => arr.map((_, i) => { let s = 0, n = 0; for (let j = Math.max(0, i - k); j <= Math.min(arr.length - 1, i + k); j++) if (arr[j] != null) { s += arr[j]; n++; } return n ? s / n : null; });

function repuntuar(lista) {
  const { wi, ws, wp } = E.w, tt = wi + ws + wp || 1, f = (a, x, y, z) => x * (a.comp_impacto || 0) + y * (a.severidad || 0) + z * (a.persistencia || 0);
  return lista.map(a => ({ a, sc: Math.min(100, Math.round(a.score * (f(a, wi, ws, wp) / tt) / (f(a, 50, 30, 20) / 100 || 1))) }))
    .sort((x, y) => y.sc - x.sc || y.a.score - x.a.score);
}
const scoreDe = a => (repuntuar([a])[0] || {}).sc ?? Math.round(a.score);
const nivelTxt = sc => sc >= 60 ? 'alta' : sc >= 35 ? 'media' : 'baja';

/* Regiones (provincias) y niveles país → región → local. Con 1.300 locales el mapa trabaja con esto. */
const media = xs => { const v = xs.filter(x => x != null); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null; };
const REGIONES = (() => {
  const m = new Map();
  D.rest.forEach(r => { const k = r.pais + '|' + r.prov; if (!m.has(k)) m.set(k, { id: k, pais: r.pais, n: r.prov, locales: [] }); m.get(k).locales.push(r); });
  return [...m.values()].map(g => {
    const pts = g.locales.map(PX), ab = g.locales.reduce((s, r) => s + r.ab, 0);
    const mats = g.locales.map(r => D.mat.find(x => x.id === r.id)).filter(Boolean);
    return { ...g, x: media(pts.map(p => p[0])), y: media(pts.map(p => p[1])), k: g.locales.length, ab, vol: g.locales.reduce((s, r) => s + r.vol, 0), m4: media(g.locales.map(r => r.m4)), v: D.sem.map((_, i) => media(mats.map(f => f.v[i]))) };
  }).sort((a, b) => (a.m4 ?? 0) - (b.m4 ?? 0));
})();
const PAISES = ['ES', 'IT', 'PT'].map(p => {
  const rs = REGIONES.filter(g => g.pais === p), locs = D.mat.filter(f => f.pais === p);
  return { id: p, n: PAIS[p], regiones: rs, k: locs.length, ab: rs.reduce((s, g) => s + g.ab, 0), m4: media(locs.map(f => f.m4)), v: D.sem.map((_, i) => media(locs.map(f => f.v[i]))) };
});

/* Color divergente que sigue al estilo activo (variables --baja, --sube y --neutro) */
function tono(v) {
  if (v == null) return 'var(--vacio, transparent)';
  const a = Math.abs(v); if (a < 2) return 'var(--neutro)';
  const p = a < 4 ? 25 : a < 7 ? 45 : a < 10 ? 65 : a < 15 ? 84 : 100;
  return `color-mix(in oklab, var(--${v < 0 ? 'baja' : 'sube'}) ${p}%, var(--neutro))`;
}
const ESCALA = [-16, -12, -8, -5, 0, 5, 8, 12, 16].map(tono);

/* ---------------------------------------------------------------- piezas visuales */
const IC = {
  inicio: '<path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"/>',
  alertas: '<path d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10 21h4"/>',
  red: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
  tareas: '<rect x="3" y="4" width="18" height="17" rx="2"/><path d="M8 10l2 2 4-4M8 16h8"/>',
  ajustes: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1A1.7 1.7 0 0 0 4.6 9a1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
  chispa: '<path d="M12 3l1.9 5.8L20 10l-5 3.6L16.8 20 12 16.4 7.2 20 9 13.6 4 10l6.1-1.2z"/>',
  ok: '<path d="M5 12l5 5L20 7"/>', cerrar: '<path d="M6 6l12 12M18 6L6 18"/>', abajo: '<path d="M6 9l6 6 6-6"/>', dcha: '<path d="M9 6l6 6-6 6"/>', izq: '<path d="M15 6l-6 6 6 6"/>',
  lupa: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>', filtro: '<path d="M3 5h18l-7 8v6l-4 2v-8z"/>', play: '<path d="M7 4l13 8-13 8z"/>', pausa: '<path d="M7 4h4v16H7zM14 4h4v16h-4z"/>',
  luna: '<path d="M20 14A8 8 0 1 1 10 4a6 6 0 0 0 10 10z"/>', sol: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  enviar: '<path d="M4 12l16-8-6 16-2-7z"/>', mas: '<circle cx="5" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="19" cy="12" r="1.6"/>', ayuda: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .8-1 1.5V14M12 17v.5"/>',
  baja: '<path d="M12 5v14M5 12l7 7 7-7"/>', sube: '<path d="M12 19V5M5 12l7-7 7 7"/>', reloj: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>', copiar: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/>',
  pulso: '<path d="M3 12h4l3-7 4 14 3-7h4"/>', volver: '<path d="M9 14L4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-3"/>', mapa: '<path d="M9 4L3 6v14l6-2 6 2 6-2V4l-6 2z"/><path d="M9 4v14M15 6v14"/>', capas: '<path d="M12 3l9 5-9 5-9-5z"/><path d="M3 13l9 5 9-5"/>',
};
const ic = (k, s = 18, w = 2) => `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${IC[k]}</svg>`;

/* Anillo de prioridad con el número dentro */
function anillo(sc, size = 46, grosor = 5, col) {
  const r = (size - grosor) / 2, c = 2 * Math.PI * r, f = Math.max(0, Math.min(1, sc / 100));
  const color = col || (sc >= 60 ? 'var(--anillo-alta, var(--baja))' : sc >= 35 ? 'var(--anillo-media, var(--ac))' : 'var(--anillo-baja, var(--tx3))');
  return `<span class="anillo-p" style="width:${size}px;height:${size}px" aria-label="Prioridad ${sc} de 100"><svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" aria-hidden="true"><circle cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="var(--pista, rgba(127,127,127,.18))" stroke-width="${grosor}"/><circle class="arco" cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="${color}" stroke-width="${grosor}" stroke-linecap="round" stroke-dasharray="${c.toFixed(1)}" stroke-dashoffset="${(c * (1 - f)).toFixed(1)}" style="--c:${c.toFixed(1)}" transform="rotate(-90 ${size / 2} ${size / 2})"/></svg><b>${sc}</b></span>`;
}

function linea(arr, W, H, lo, hi, pad = 0) {
  const n = arr.length, sx = (W - 2 * pad) / Math.max(1, n - 1); let d = '', pen = false;
  for (let i = 0; i < n; i++) { const v = arr[i]; if (v == null) { pen = false; continue; } d += (pen ? 'L' : 'M') + (pad + i * sx).toFixed(1) + ' ' + (H - pad - (v - lo) / (hi - lo || 1) * (H - 2 * pad)).toFixed(1); pen = true; }
  return d;
}
let _gid = 0;
function spark(a, W = 110, H = 34) {
  const S0 = serie(a); if (!S0) return '';
  const r = suave(S0.r), e = suave(S0.e), N = r.length, xs = r.concat(e).filter(v => v != null), lo = Math.min(...xs) * .9, hi = Math.max(...xs) * 1.04, sx = W / (N - 1);
  const zx = Math.max(0, a.t0 - S0.i0) * sx, zr = Math.min(N - 1, a.t1 - S0.i0) * sx, id = 'sp' + (++_gid), col = colImp(a.impacto_eur), dl = linea(r, W, H, lo, hi, 1);
  return `<svg class="spark" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" aria-hidden="true"><defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${col}" stop-opacity=".35"/><stop offset="1" stop-color="${col}" stop-opacity="0"/></linearGradient></defs><rect x="${zx.toFixed(1)}" y="0" width="${Math.max(0, zr - zx).toFixed(1)}" height="${H}" fill="${col}" opacity=".08"/><path d="${dl}L${W - 1} ${H}L1 ${H}Z" fill="url(#${id})"/><path d="${linea(e, W, H, lo, hi, 1)}" fill="none" stroke="var(--tx3)" stroke-width="1" stroke-dasharray="2 3"/><path d="${dl}" fill="none" stroke="${col}" stroke-width="1.6" stroke-linejoin="round"/></svg>`;
}

const tip = (() => { let el; const g = () => el || (el = $('#tip')); return { ver(html, x, y) { const t = g(); t.innerHTML = html; t.classList.add('on'); const w = t.offsetWidth, h = t.offsetHeight; t.style.left = Math.min(innerWidth - w - 8, x + 14) + 'px'; t.style.top = Math.max(8, y - h - 12) + 'px'; }, fuera() { g().classList.remove('on'); } }; })();

function contar(root) {
  $$('[data-cuenta]', root).forEach(el => {
    const v = +el.dataset.cuenta, f = el.dataset.fmt, fmt = x => f === 'eur' ? eur(x) : f === 'eurk' ? eurK(x) : f === 'pct' ? pct(x) : f === 'dec' ? coma(x) : Math.round(x).toString();
    if (!MOV) { el.textContent = fmt(v); return; }
    const t0 = performance.now(), dur = 1000;
    const paso = now => { const k = Math.min(1, (now - t0) / dur), e = 1 - Math.pow(1 - k, 4); el.textContent = fmt(v * e); if (k < 1) requestAnimationFrame(paso); };
    requestAnimationFrame(paso);
  });
}

/* Gráfico de área con degradado. modo: 'semanal' (suavizado) o 'diario'. */
function area(host, a, o = {}) {
  const S = serie(a), modo = o.modo || 'semanal', H = o.H || 260, ce = getComputedStyle(host), hueco = parseFloat(ce.paddingLeft) + parseFloat(ce.paddingRight) || 0;
  const W = Math.max(160, Math.round((host.clientWidth || 640) - hueco - 44));
  const r = modo === 'semanal' ? suave(S.r) : S.r, e = modo === 'semanal' ? suave(S.e) : S.e, N = r.length;
  const k = (modo === 'semanal' ? .7 : 1.4) * (S.sd || 0), sup = e.map(v => v == null ? null : v + k), inf = e.map(v => v == null ? null : Math.max(0, v - k));
  const hi = Math.max(...r.concat(sup).filter(v => v != null)) * 1.1, lo = 0;
  const X = i => i * W / (N - 1), Y = v => H - (v - lo) / (hi - lo) * H;
  let banda = ''; for (let i = 0; i < N; i++) if (sup[i] != null) banda += (banda ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(sup[i]).toFixed(1);
  for (let i = N - 1; i >= 0; i--) if (inf[i] != null) banda += 'L' + X(i).toFixed(1) + ' ' + Y(inf[i]).toFixed(1); banda += 'Z';
  const t0 = Math.max(0, a.t0 - S.i0), td = Math.min(N - 1, a.td - S.i0), t1 = Math.min(N - 1, a.t1 - S.i0);
  const paso = Math.pow(10, Math.floor(Math.log10(hi / 3))), st = paso * Math.ceil(hi / 4 / paso);
  let ejes = ''; for (let v = st; v < hi; v += st) ejes += `<div class="g-rej" style="top:${Y(v)}px"></div><div class="g-y" style="top:${Y(v)}px">${v.toLocaleString('es-ES')}</div>`;
  for (let i = 0; i < N; i++) if (dt(S.i0 + i).getUTCDate() === 1) ejes += `<div class="g-x" style="left:${X(i)}px;${X(i) > W - 24 ? 'transform:translateX(-100%)' : ''}">${mes(S.i0 + i)}</div>`;
  { const filas = [-1e9, -1e9]; (o.sinFest ? [] : D.fest).map(f => [f[0] + D.i0 - S.i0, f[1]]).filter(f => f[0] >= 0 && f[0] < N).sort((p, q) => p[0] - q[0]).forEach(f => {
      const w = f[1].length * 6 + 18, x = X(f[0]), ini = Math.max(0, Math.min(W - w, x - w / 2)), fila = filas.findIndex(fin => ini > fin + 6);
      if (fila < 0) return; filas[fila] = ini + w;
      ejes += `<div class="g-fest" style="left:${ini.toFixed(0)}px;bottom:${4 + fila * 24}px;transform:none" title="${esc(f[1])}"><i style="left:${(x - ini).toFixed(0)}px"></i>${esc(f[1])}</div>`; }); }
  const id = 'ga' + (++_gid), col = colImp(a.impacto_eur), dr = linea(r, W, H, lo, hi), clave = a.alerta_id + modo + (o.clave || '');
  const dibujar = MOV && !E.dibujadas.has(clave); E.dibujadas.add(clave);
  host.innerHTML = `<div class="graf${dibujar ? ' crece' : ''}" style="height:${H}px">${ejes}
    <svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" preserveAspectRatio="none" role="img" aria-label="Ventas ${modo === 'semanal' ? 'suavizadas' : 'diarias'} frente a lo habitual">
      <defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="var(--area1, ${col})" stop-opacity=".55"/><stop offset=".7" stop-color="var(--area2, ${col})" stop-opacity=".08"/><stop offset="1" stop-color="var(--area2, ${col})" stop-opacity="0"/></linearGradient>
      <linearGradient id="${id}z" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${col}" stop-opacity=".16"/><stop offset="1" stop-color="${col}" stop-opacity=".02"/></linearGradient></defs>
      <rect x="${X(t0)}" y="0" width="${Math.max(0, X(t1) - X(t0))}" height="${H}" fill="url(#${id}z)"/>
      <path d="${banda}" fill="var(--banda)"/>
      <path class="g-area" d="${dr}L${W} ${H}L0 ${H}Z" fill="url(#${id})"/>
      ${(() => { let d = ''; for (let i = t0; i <= t1; i++) if (r[i] != null && e[i] != null) d += (d ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(r[i]).toFixed(1); for (let i = t1; i >= t0; i--) if (r[i] != null && e[i] != null) d += 'L' + X(i).toFixed(1) + ' ' + Y(e[i]).toFixed(1); return d ? `<path class="g-brecha" d="${d}Z" fill="${col}"/>` : ''; })()}
      <path d="${linea(e, W, H, lo, hi)}" fill="none" stroke="var(--tx3)" stroke-width="1.5" stroke-dasharray="5 5"/>
      <path class="g-linea" pathLength="1" d="${dr}" fill="none" stroke="var(--linea, var(--tx))" stroke-width="${modo === 'semanal' ? 2.6 : 1.8}" stroke-linejoin="round" stroke-linecap="round"/>
      <line x1="${X(td)}" x2="${X(td)}" y1="0" y2="${H}" stroke="var(--tx)" stroke-width="1" stroke-dasharray="2 3"/>
    </svg>
    ${(() => {
      const w0 = 74, wd = 150, x0 = X(t0), xd = X(td), l0 = x0 - w0 < 0 ? 'der' : 'izq', ld = xd + wd > W ? 'izq' : 'der';
      const caja = (x, w, l) => l === 'izq' ? [x - w, x] : [x, x + w], b0 = caja(x0, w0, l0), bd = caja(xd, wd, ld);
      const choca = b0[0] < bd[1] + 8 && bd[0] < b0[1] + 8;
      const et = (x, l, html) => `<div class="g-anot ${l}" style="left:${x.toFixed(0)}px">${html}</div>`;
      const tD = `<b>${fecha(a.td)} · Vigía avisa</b>${a.td - a.t0} días después`;
      return choca ? et(xd, ld, `<b><span style="color:${col}">${fecha(a.t0)} empieza</span></b>${tD}`)
        : et(x0, l0, `<b style="color:${col}">${fecha(a.t0)}</b>empieza`) + et(xd, ld, tD);
    })()}
    <div class="g-guia"></div><div class="g-bola"></div></div>`;
  const g = $('.graf', host), guia = $('.g-guia', g), bola = $('.g-bola', g);
  g.addEventListener('pointermove', ev => {
    const b = g.getBoundingClientRect(), i = Math.max(0, Math.min(N - 1, Math.round((ev.clientX - b.left) / W * (N - 1))));
    if (r[i] == null) return; g.classList.add('activo');
    guia.style.left = X(i) + 'px'; bola.style.left = X(i) + 'px'; bola.style.top = Y(r[i]) + 'px';
    const d = dt(S.i0 + i), dif = e[i] ? (r[i] / e[i] - 1) * 100 : null;
    tip.ver(`<b>${modo === 'semanal' ? 'Semana en torno al ' : DSEM[d.getUTCDay()] + ' '}${fecha(S.i0 + i)}</b><br>Real ${eur(r[i])}${modo === 'semanal' ? '/día' : ''}<br>Lo habitual ${eur(e[i])}${dif != null ? '<br><b>' + pct(dif) + '</b>' : ''}`, ev.clientX, ev.clientY);
  });
  g.addEventListener('pointerleave', () => { tip.fuera(); g.classList.remove('activo'); });
}

/* Lo perdido acumulado (escalado al impacto oficial) + proyección */
function acumulado(host, a, H = 120) {
  const S = serie(a), off = Math.max(0, a.t0 - S.i0), fin0 = Math.min(S.r.length - 1, a.t1 - S.i0);
  let c = 0; const acc = []; for (let i = off; i <= fin0; i++) { if (S.r[i] != null && S.e[i] != null) c += S.r[i] - S.e[i]; acc.push(c); }
  if (c && a.impacto_eur) { const f = a.impacto_eur / c; for (let i = 0; i < acc.length; i++) acc[i] *= f; c = a.impacto_eur; }
  const proy = a.estado === 'abierta' ? (a.impacto_proyectado_4s_eur || 0) : 0, tot = acc.length + (proy ? 28 : 0), fin = c + proy;
  const W = Math.max(240, host.clientWidth || 380), lo = Math.min(0, fin, ...acc) * 1.12, hi = Math.max(0, fin, ...acc) * 1.12 || 1;
  const sx = W / (tot - 1), Y = v => H - (v - lo) / (hi - lo) * H, id = 'ac' + (++_gid), col = colImp(c);
  let d = ''; acc.forEach((v, i) => d += (i ? 'L' : 'M') + (i * sx).toFixed(1) + ' ' + Y(v).toFixed(1));
  const xa = (acc.length - 1) * sx;
  host.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%" height="${H}" preserveAspectRatio="none" role="img" aria-label="Diferencia acumulada"><defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${col}" stop-opacity=".05"/><stop offset="1" stop-color="${col}" stop-opacity=".35"/></linearGradient></defs><path d="${d}L${xa} ${Y(0)}L0 ${Y(0)}Z" fill="url(#${id})"/><line x1="0" x2="${W}" y1="${Y(0)}" y2="${Y(0)}" stroke="var(--ln2)"/><path class="g-linea" pathLength="1" d="${d}" fill="none" stroke="${col}" stroke-width="2.4"/>${proy ? `<path d="M${xa} ${Y(c)}L${W} ${Y(fin)}" fill="none" stroke="${col}" stroke-width="2" stroke-dasharray="5 5"/><circle cx="${xa}" cy="${Y(c)}" r="4.5" fill="${col}"/>` : ''}</svg>`;
  return { c, fin, proy };
}

/* ---------------------------------------------------------------- mapa por regiones con zoom
   Vista general: una burbuja por región (tamaño = nº de locales, color = desviación, halo = alertas abiertas).
   Al pulsar una región, el mapa se acerca y aparecen sus locales. */
function mapaRed(host, o = {}) {
  const st = { foco: null, vb: VB.slice(), valorLoc: o.valorLoc || (r => r.m4), valorReg: o.valorReg || (g => g.m4), abLoc: o.abLoc || (r => r.ab > 0), abReg: o.abReg || (g => g.ab > 0) };
  host.classList.add('mapa-red');
  const kmax = Math.max(...REGIONES.map(g => g.k));
  host.innerHTML = `<svg class="m-svg" viewBox="${VB.join(' ')}" role="img" aria-label="Mapa de la red por regiones">
      <defs><radialGradient id="halo-${host.id}"><stop offset="0" stop-color="var(--halo, var(--baja))" stop-opacity=".55"/><stop offset="1" stop-color="var(--halo, var(--baja))" stop-opacity="0"/></radialGradient></defs>
      <path class="m-otros" d="${D.mapa.otros}"/><path class="m-propios" d="${D.mapa.propios}"/>
      <g class="m-halos"></g><g class="m-locs"></g><g class="m-regs"></g></svg>
    <div class="m-barra"><button class="m-volver" hidden>${ic('izq', 15)} Toda la red</button><span class="m-tit"></span></div>`;
  const svg = $('.m-svg', host), gR = $('.m-regs', host), gL = $('.m-locs', host), gH = $('.m-halos', host);
  const esc1 = () => st.vb[2] / VB[2];
  function pintar(anim) {
    host.classList.toggle('sin-anim', !anim); host.classList.toggle('con-foco', !!st.foco);
    const s = esc1(), foco = st.foco, now = performance.now(), fP = `animation-delay:-${(now % 2400).toFixed(0)}ms`, fH = `animation-delay:-${(now % 3200).toFixed(0)}ms`;
    gH.innerHTML = foco ? '' : REGIONES.filter(g => st.abReg(g)).map(g => `<circle class="m-halo" style="${fH}" cx="${g.x}" cy="${g.y}" r="${(22 + 14 * Math.sqrt(g.k / kmax)) * s * 1.6}" fill="url(#halo-${host.id})"/>`).join('');
    gR.innerHTML = foco ? '' : REGIONES.map((g, i) => {
      const rr = (11 + 16 * Math.sqrt(g.k / kmax)), v = st.valorReg(g);
      return `<g class="m-reg" data-g="${g.id}" tabindex="0" role="button" aria-label="${esc(g.n)}: ${g.k} locales, ${pct(v)}" style="--d:${i * 30}ms">
        <circle class="m-burb" cx="${g.x}" cy="${g.y}" r="${rr}" fill="${tono(v)}"/>
        ${st.abReg(g) ? `<circle class="m-pulso" style="${fP}" cx="${g.x}" cy="${g.y}" r="${rr}"/>` : ''}
        <text x="${g.x}" y="${g.y + 4}" class="m-num">${g.k}</text>
        <text x="${g.x}" y="${g.y + rr + 14}" class="m-nom">${esc(g.n)}</text></g>`;
    }).join('');
    gL.innerHTML = !foco ? '' : REGIONES.find(g => g.id === foco).locales.map((r, i) => {
      const [x, y] = PX(r), v = st.valorLoc(r), rr = 6.5 * s * 1.7;
      return `<g class="m-loc" data-r="${r.id}" style="--d:${i * 40}ms">${st.abLoc(r) ? `<circle class="m-pulso" style="${fP}" cx="${x}" cy="${y}" r="${rr}"/>` : ''}<circle class="m-punto" cx="${x}" cy="${y}" r="${rr}" fill="${tono(v)}" stroke-width="${1.5 * s}"/><text x="${x}" y="${y - rr - 4 * s}" class="m-nomloc" style="font-size:${11 * s * 1.05}px;stroke-width:${3 * s}px">${esc(r.n.replace(/^(BK|PLK|TH) /, ''))}</text></g>`;
    }).join('');
    $('.m-volver', host).hidden = !foco;
    $('.m-tit', host).textContent = foco ? REGIONES.find(g => g.id === foco).n + ' · ' + REGIONES.find(g => g.id === foco).k + ' locales' : (o.titulo || REGIONES.length + ' regiones · ' + D.rest.length + ' locales');
  }
  function animarVB(dest) {
    const ini = st.vb.slice(), t0 = performance.now(), dur = MOV ? 650 : 1;
    const paso = now => { const k = Math.min(1, (now - t0) / dur), e = k < .5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2; st.vb = ini.map((v, i) => v + (dest[i] - v) * e); svg.setAttribute('viewBox', st.vb.map(v => v.toFixed(2)).join(' ')); if (k < 1) requestAnimationFrame(paso); else pintar(true); };
    requestAnimationFrame(paso);
  }
  function enfocar(id) {
    tip.fuera(); st.foco = id; const g = REGIONES.find(x => x.id === id), pts = g.locales.map(PX);
    const x0 = Math.min(...pts.map(p => p[0])), x1 = Math.max(...pts.map(p => p[0])), y0 = Math.min(...pts.map(p => p[1])), y1 = Math.max(...pts.map(p => p[1]));
    let w = Math.max(70, (x1 - x0) * 2.2), h = w * VB[3] / VB[2]; h = Math.max(h, (y1 - y0) * 2.2); w = h * VB[2] / VB[3];
    gR.innerHTML = gH.innerHTML = ''; animarVB([(x0 + x1) / 2 - w / 2, (y0 + y1) / 2 - h / 2, w, h]); o.alEnfocar && o.alEnfocar(g);
  }
  function general() { tip.fuera(); st.foco = null; gL.innerHTML = ''; animarVB(VB.slice()); o.alEnfocar && o.alEnfocar(null); }
  host.addEventListener('click', ev => {
    const g = ev.target.closest('.m-reg'), l = ev.target.closest('.m-loc');
    if (g) enfocar(g.dataset.g); else if (l) o.alLocal && o.alLocal(REST.get(l.dataset.r));
    else if (ev.target.closest('.m-volver')) general();
  });
  host.addEventListener('keydown', ev => { const g = ev.target.closest('.m-reg'); if (g && (ev.key === 'Enter' || ev.key === ' ')) { ev.preventDefault(); enfocar(g.dataset.g); } });
  host.addEventListener('pointermove', ev => {
    const g = ev.target.closest('.m-reg'), l = ev.target.closest('.m-loc');
    if (g) { const x = REGIONES.find(r => r.id === g.dataset.g); tip.ver(`<b>${esc(x.n)}</b> · ${PAIS[x.pais]}<br>${x.k} locales · ${pct(st.valorReg(x))}<br>${x.ab ? x.ab + ' con alerta abierta' : 'sin alertas abiertas'}<br><small>Pulsa para acercarte</small>`, ev.clientX, ev.clientY); }
    else if (l) { const r = REST.get(l.dataset.r); tip.ver(`<b>${esc(r.n)}</b><br>${MARCA_N[r.m]} · ${esc(r.tip)}<br>${pct(st.valorLoc(r))}${r.ab ? '<br>Alerta abierta' : ''}`, ev.clientX, ev.clientY); }
    else tip.fuera();
  });
  host.addEventListener('pointerleave', () => tip.fuera());
  pintar(true);
  return { pintar, enfocar, general, set(k, f) { st[k] = f; pintar(false); }, estado: st };
}

/* ---------------------------------------------------------------- matriz por niveles (país → región → local) */
function matrizNiveles(host, o = {}) {
  const abiertos = new Set(o.abiertos || ['ES']);
  const marcasMes = {}; let prev = ''; D.semA.forEach((a, i) => { const m = mes(a); if (m !== prev) { marcasMes[i] = m; prev = m; } });
  const celdas = (v, nivel) => v.map((x, i) => `<i data-i="${i}" data-v="${x == null ? '' : x.toFixed(1)}" style="background:${tono(x)}"></i>`).join('');
  const fila = (cls, id, nombre, extra, v, m4, ab, plegable, abierto) => `<div class="mn-f ${cls}${abierto ? ' abierto' : ''}" data-id="${id}" ${plegable ? 'role="button" tabindex="0" aria-expanded="' + abierto + '"' : ''}>
      <span class="mn-n">${plegable ? `<span class="mn-flecha">${ic('dcha', 13, 2.4)}</span>` : '<span class="mn-flecha"></span>'}<span class="mn-t">${esc(nombre)}</span><small>${extra}</small></span>
      ${celdas(v)}<span class="mn-p ${(m4 ?? 0) < -3 ? 'baja-tx' : (m4 ?? 0) > 3 ? 'sube-tx' : ''}">${pct(m4, 1)}</span><span class="mn-ab">${ab ? `<b>${ab}</b>` : ''}</span></div>`;
  function pintar() {
    let h = `<div class="mn-f mn-cab"><span class="mn-n">${o.cab || 'País · región · local'}</span>${D.sem.map((_, i) => `<span>${marcasMes[i] || ''}</span>`).join('')}<span class="mn-p">4 sem.</span><span class="mn-ab" title="Alertas abiertas">${ic('alertas', 12)}</span></div>`;
    PAISES.forEach(p => {
      h += fila('mn-pais', p.id, p.n, p.k + ' locales', p.v, p.m4, p.ab, true, abiertos.has(p.id));
      if (!abiertos.has(p.id)) return;
      p.regiones.forEach(g => {
        h += fila('mn-reg', g.id, g.n, g.k + ' loc.', g.v, g.m4, g.ab, true, abiertos.has(g.id));
        if (!abiertos.has(g.id)) return;
        g.locales.map(r => D.mat.find(x => x.id === r.id)).filter(Boolean).sort((a, b) => (a.m4 ?? 0) - (b.m4 ?? 0)).forEach(f => { h += fila('mn-loc', f.id, f.n, MARCA_N[f.m], f.v, f.m4, f.ab, false, false); });
      });
    });
    host.innerHTML = h;
  }
  const alternar = id => { abiertos.has(id) ? abiertos.delete(id) : abiertos.add(id); pintar(); };
  host.classList.add('matriz-niv');
  host.addEventListener('click', ev => { const f = ev.target.closest('.mn-f[role=button]'); if (f) alternar(f.dataset.id); else { const l = ev.target.closest('.mn-loc'); if (l && o.alLocal) o.alLocal(REST.get(l.dataset.id)); } });
  host.addEventListener('keydown', ev => { const f = ev.target.closest('.mn-f[role=button]'); if (f && (ev.key === 'Enter' || ev.key === ' ')) { ev.preventDefault(); alternar(f.dataset.id); setTimeout(() => $(`.mn-f[data-id="${f.dataset.id}"]`, host)?.focus(), 0); } });
  host.addEventListener('pointermove', ev => { const c = ev.target.closest('i[data-i]'); if (!c) return tip.fuera(); const f = c.closest('.mn-f'), n = $('.mn-t', f).textContent; tip.ver(`<b>${esc(n)}</b><br>Semana del ${fecha(D.semA[+c.dataset.i])}<br>${c.dataset.v === '' ? 'sin dato' : pct(+c.dataset.v) + ' frente a su nivel'}`, ev.clientX, ev.clientY); });
  host.addEventListener('pointerleave', () => tip.fuera());
  pintar();
  return { pintar };
}

/* Barras semanales de toda la red */
function barrasRed(host, o = {}) {
  const tope = Math.max(...D.sem.map(Math.abs));
  host.innerHTML = `<div class="barras">${D.sem.map((p, i) => {
    const op = o.foco == null ? (i >= D.sem.length - 4 ? 1 : .6) : (i === o.foco ? 1 : .3);
    return `<div class="bw" data-i="${i}"><div>${p > 0 ? `<b style="height:${(p / tope * 100).toFixed(0)}%;background:var(--sube);opacity:${op};animation-delay:${i * 16}ms"></b>` : ''}</div><div>${p < 0 ? `<b style="height:${(-p / tope * 100).toFixed(0)}%;background:var(--baja);opacity:${op};animation-delay:${i * 16}ms"></b>` : ''}</div></div>`;
  }).join('')}</div>`;
  host.onpointermove = ev => { const b = ev.target.closest('.bw'); if (!b) return tip.fuera(); const i = +b.dataset.i; tip.ver(`<b>Semana del ${fecha(D.semA[i])}</b><br>${eur(D.semR[i])} vendidos<br>${pct(D.sem[i])} frente a lo habitual`, ev.clientX, ev.clientY); };
  host.onpointerleave = () => tip.fuera();
}

/* ---------------------------------------------------------------- contexto, plan de la IA y textos */
function contexto(a) {
  const out = [];
  out.push(['Restaurantes comparables', a.comparables_pct == null ? 'sin dato' : pct(a.comparables_pct) + ', ya descontado']);
  const fest = D.fest.map(f => [f[0] + D.i0, f[1]]).filter(f => f[0] >= a.t0 && f[0] <= a.t1).map(f => f[1]);
  out.push(['Festivos en el periodo', fest.length ? fest.join(', ') + ', ajustado' : 'ninguno']);
  const camp = D.camp.map(c => [c[0] + D.i0, c[1] + D.i0, c[2]]).filter(c => c[1] >= a.t0 && c[0] <= a.t1).map(c => c[2]);
  out.push(['Campañas activas', camp.length ? camp.join(', ') + ', descontada' : 'ninguna']);
  out.push(['Estacionalidad', 'incluida en lo habitual']);
  out.push(['Otros canales del local', a.canales_afectados ? 'también: ' + a.canales_afectados : (a.canal === 'Todos los canales' ? 'afecta al total del local' : 'sin ninguna alerta')]);
  return out;
}
function planIA(a) { return E.planes[a.alerta_id] || planBase(a); }
function planBase(a) {
  const sube = a.impacto_eur > 0;
  const pasos = [
    { k: 'asignar', t: `Asignar a la responsable de la zona ${a.zona}`, d: 'Recibe el resumen con las cifras y el gráfico.' },
    { k: 'revisar', t: a.recomendacion.replace(/\.$/, ''), d: 'Tarea para esta semana, con el gerente del local.' },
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
      const r = await api('/api/copilot', { pregunta: `Rehaz el plan de tres pasos para esta alerta teniendo en cuenta esta indicación: «${txt}». Responde solo con tres líneas, sin introducción, con el formato «1. Acción | detalle breve».`, alerta_id: a.alerta_id });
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

/* ---------------------------------------------------------------- filtros en lenguaje natural */
const PROVS = [...new Set(D.rest.map(r => r.prov))];
function filtroNatural(q) {
  const s = sinTilde(q), f = {}, partes = [];
  if (/\bbk\b|burger/.test(s)) { f.marca = 'BK'; partes.push('Burger King'); }
  if (/popeyes|\bplk\b/.test(s)) { f.marca = 'PLK'; partes.push('Popeyes'); }
  if (/tim|hortons|\bth\b/.test(s)) { f.marca = 'TH'; partes.push('Tim Hortons'); }
  if (/espana|espanha|spagna|spain/.test(s)) { f.pais = 'ES'; partes.push('España'); }
  if (/italia|italy/.test(s)) { f.pais = 'IT'; partes.push('Italia'); }
  if (/portugal|portogallo/.test(s)) { f.pais = 'PT'; partes.push('Portugal'); }
  const pv = PROVS.find(p => s.includes(sinTilde(p))); if (pv) { f.prov = pv; partes.push(pv); }
  if (/drive/.test(s)) { f.canal = 'Drive'; partes.push('Drive'); } else if (/sala|dine/.test(s)) { f.canal = 'Sala'; partes.push('Sala'); } else if (/delivery|domicilio|consegna|entrega/.test(s)) { f.canal = 'Delivery'; partes.push('Delivery'); } else if (/llevar|levar|asporto|takeaway|take away/.test(s)) { f.canal = 'Para llevar'; partes.push('Para llevar'); }
  if (/caen|caida|baja|pierde|menos|caem|queda|perde|calan|calo|drop|fall|down|losing|declin/.test(s)) { f.dir = -1; partes.push('que caen'); }
  if (/suben|subida|mejora|crece|mas\b|sobem|melhora|cresc|salgono|miglior|rise|rising|up\b|grow|improv/.test(s) && !f.dir) { f.dir = 1; partes.push('que suben'); }
  if (/abiert|abert|apert|open/.test(s)) { f.estado = 'abierta'; partes.push('abiertas'); }
  if (/cerrad|fechad|chius|closed/.test(s)) { f.estado = 'cerrada'; partes.push('cerradas'); }
  if (/tendencia|poco a poco|pouco a pouco|tendenza|trend|gradual/.test(s)) { f.tipo = 'cambio_tendencia'; partes.push('cambio de tendencia'); }
  if (/nivel|livello|level/.test(s)) { f.tipo = 'cambio_nivel'; partes.push('cambio de nivel'); }
  if (/alta|urgente|high|urgent/.test(s)) { f.prio = 'alta'; partes.push('prioridad alta'); }
  f.txt = partes.join(' · ');
  return f;
}
function aplicarFiltro(lista, f) {
  return lista.filter(a => (!f.marca || MARCA[a.marca] === f.marca) && (!f.pais || a.pais === f.pais) && (!f.prov || a.provincia === f.prov) && (!f.canal || a.canal === f.canal)
    && (!f.dir || Math.sign(a.impacto_eur) === f.dir) && (!f.estado || (f.estado === 'abierta') === (a.estado === 'abierta')) && (!f.tipo || a.tipo_alerta === f.tipo) && (!f.prio || scoreDe(a) >= 60));
}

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

/* ---------------------------------------------------------------- servidor (vigia servir)
   Abierta como fichero no hay servidor y todo se resuelve en el navegador. Servida con `vigia servir`:
   las valoraciones se guardan en outputs/feedback.csv y, si hay IA configurada, el asistente y la explicación
   de cada alerta los redacta la IA (/api/copilot, /api/explicar) con las cifras comprobadas por el motor. */
const SRV = { on: false, ia: false };
SRV.listo = /^https?:$/.test(location.protocol)
  ? fetch('/api/estado', { cache: 'no-store' }).then(r => r.ok ? r.json() : {}).then(j => { SRV.on = !!j.servidor; SRV.ia = !!j.ia; }).catch(() => { })
  : Promise.resolve();
async function api(ruta, datos) {
  const r = await fetch(ruta, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...datos, idioma: IDI }) });
  if (!r.ok) throw new Error('HTTP ' + r.status);
  return r.json();
}
const VALOR_API = { real: 'util', explicada: 'conocida', falsa: 'ruido' };
const guardarValor = (a, k) => SRV.on ? api('/api/feedback', { alerta_id: a.alerta_id, valor: VALOR_API[k] || '' }).then(r => !!r.guardado).catch(() => false) : Promise.resolve(false);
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

/* ---------------------------------------------------------------- tareas, avisos, celebración */
function aviso(txt, deshacer, icono = 'ok') {
  const el = document.createElement('div'); el.className = 'aviso'; el.setAttribute('role', 'status');
  el.innerHTML = `<span class="av-ic">${ic(icono, 15, 2.6)}</span><span>${esc(txt)}</span>${deshacer ? '<button>Deshacer</button>' : ''}`;
  $('#avisos').appendChild(el);
  const quitar = () => { el.classList.add('sale'); setTimeout(() => el.remove(), 260); };
  if (deshacer) $('button', el).onclick = () => { deshacer(); quitar(); };
  setTimeout(quitar, 4200);
}
let _ac;
function sonido(tipo = 'ok') {
  if (!E.sonido) return;
  try {
    _ac = _ac || new (window.AudioContext || window.webkitAudioContext)();
    const notas = tipo === 'fin' ? [660, 880, 1320] : [740, 1100];
    notas.forEach((f, i) => { const o = _ac.createOscillator(), g = _ac.createGain(); o.type = 'sine'; o.frequency.value = f; g.gain.setValueAtTime(0, _ac.currentTime + i * .09); g.gain.linearRampToValueAtTime(.12, _ac.currentTime + i * .09 + .015); g.gain.exponentialRampToValueAtTime(.0001, _ac.currentTime + i * .09 + .35); o.connect(g).connect(_ac.destination); o.start(_ac.currentTime + i * .09); o.stop(_ac.currentTime + i * .09 + .4); });
  } catch (e) { }
}
function confeti(colores) {
  if (!MOV) return;
  const cv = document.createElement('canvas'); cv.className = 'confeti'; cv.width = innerWidth; cv.height = innerHeight; document.body.appendChild(cv);
  const cx = cv.getContext('2d'), cols = colores || ['#FF5C8A', '#6E5BFF', '#FFB86B', '#3DD6B0', '#3D7BFF'];
  const ps = Array.from({ length: 140 }, () => ({ x: innerWidth / 2 + (Math.random() - .5) * 200, y: innerHeight * .55, vx: (Math.random() - .5) * 14, vy: -Math.random() * 15 - 6, r: Math.random() * 6 + 3, c: cols[Math.floor(Math.random() * cols.length)], g: Math.random() * Math.PI, vg: (Math.random() - .5) * .3 }));
  const t0 = performance.now();
  const paso = now => {
    cx.clearRect(0, 0, cv.width, cv.height);
    ps.forEach(p => { p.vy += .42; p.vx *= .99; p.x += p.vx; p.y += p.vy; p.g += p.vg; cx.save(); cx.translate(p.x, p.y); cx.rotate(p.g); cx.fillStyle = p.c; cx.fillRect(-p.r / 2, -p.r / 4, p.r, p.r / 2); cx.restore(); });
    if (now - t0 < 2600) requestAnimationFrame(paso); else cv.remove();
  };
  requestAnimationFrame(paso);
}
const ESTADOS_T = [['pend', 'Pendiente'], ['curso', 'En curso'], ['hecho', 'Hecho']];
function nuevaTarea(a, txt, estado = 'pend') {
  const t = { id: 't' + Date.now() + Math.random().toString(36).slice(2, 5), alerta: a.alerta_id, txt, estado, quien: 'Zona ' + a.zona, cuando: fecha(D.hoy) };
  E.tareas.push(t); return t;
}
function progresoTareas() { const n = E.tareas.length, h = E.tareas.filter(t => t.estado === 'hecho').length; return { n, h }; }

/* Transición entre vistas con la View Transitions API cuando existe */
function vt(fn) { if (MOV && document.startViewTransition) return document.startViewTransition(fn); fn(); return null; }

/* ---------------------------------------------------------------- panel de alerta (contenido común)
   Todas las secciones abiertas, con índice para saltar y cabeceras que pliegan. */
const SECCIONES = [['resumen', 'Resumen'], ['grafico', 'Ventas'], ['plan', 'Qué hacer'], ['ruido', 'Por qué no es ruido'], ['prioridad', 'Prioridad'], ['impacto', 'Impacto'], ['pregunta', 'Pregunta'], ['fuentes', 'Fuentes']];
const pasosPlan = plan => plan.map((p, i) => `<li data-paso="${p.k}"><span class="pp-n">${i + 1}</span><span><b>${esc(p.t)}</b>${p.d ? `<small>${esc(p.d)}</small>` : ''}</span><span class="pp-ok">${ic('ok', 14, 3)}</span></li>`).join('');
function htmlPanel(a) {
  const sc = scoreDe(a), c = colImp(a.impacto_eur), ab = a.estado === 'abierta', plan = planIA(a);
  const sec = (id, tit, cuerpo, extra = '') => `<section class="p-sec" id="ps-${id}" data-sec="${id}"><button class="p-cab" aria-expanded="true" aria-controls="pc-${id}"><span>${tit}</span><span class="p-chev">${ic('abajo', 16, 2.2)}</span></button><div class="p-cuerpo" id="pc-${id}"><div class="p-in">${extra ? `<div class="p-herr">${extra}</div>` : ''}${cuerpo}</div></div></section>`;
  return `
  <header class="p-head">
    <div class="p-top">${anillo(sc, 64, 6)}<div class="p-meta">
      <div class="p-chips"><span class="chip">${tipoTxt(a.tipo_alerta)}</span><span class="chip">${esc(a.canal)}</span>${ab ? `<span class="chip ab">Abierta · ${a.dias} días</span>` : `<span class="chip">Cerrada · ${a.dias} días</span>`}<span class="chip ${a.confianza === 'Alta' ? 'ok' : ''}">${a.confianza === 'Alta' ? ic('ok', 12, 2.8) : ''} Confianza ${String(a.confianza).toLowerCase()}</span></div>
      <h2 class="p-tit">${esc(a.titulo)}</h2>
      <div class="p-lugar">${esc(a.restaurante)} · ${esc(a.marca)} · ${esc(a.provincia)}, ${PAIS[a.pais]} · zona ${esc(a.zona)}</div></div>
      <button class="p-cerrar" data-cerrar aria-label="Cerrar">${ic('cerrar', 20)}</button></div>
    <nav class="p-indice" aria-label="Secciones de la alerta">${SECCIONES.map(([k, n], i) => `<a href="#ps-${k}" data-ir-sec="${k}" class="${i === 0 ? 'on' : ''}">${n}</a>`).join('')}</nav>
  </header>
  <div class="p-scroll">
    ${sec('resumen', 'Resumen', `
      <div class="p-ia"><span class="ia-et">${ic('chispa', 14)} <span data-ia-et>Explicación · cifras comprobadas</span></span><p class="p-expl"></p></div>
      <div class="p-hechos">
        <div><small>Diferencia</small><b class="num" style="color:${c}" data-cuenta="${a.impacto_eur}" data-fmt="eur">${eur(a.impacto_eur)}</b><small>${pct(a.desviacion_pct)} sobre lo habitual</small></div>
        <div><small>${ab ? 'Si sigue igual, 4 semanas' : 'Nivel en el episodio'}</small><b class="num">${ab ? eur(a.impacto_proyectado_4s_eur) : pct(a.desviacion_actual_pct)}</b><small>${ab ? 'más a sumar' : 'frente a su nivel anterior'}</small></div>
        <div><small>Palanca</small><b class="num">${pct(a.tickets_pct)}</b><small>tickets · ticket medio ${pct(a.ticket_medio_pct)}</small></div>
        <div><small>Vendido</small><b class="num">${eurK(a.real_eur).replace('+', '')}</b><small>habitual ${eurK(a.esperado_eur).replace('+', '')}</small></div>
      </div>`)}
    ${sec('grafico', 'Ventas frente a lo habitual', `<div class="g-host" data-graf></div>
      <div class="g-ley"><span><i class="l-real"></i>Ventas</span><span><i class="l-esp"></i>Lo habitual</span><span><i class="l-banda"></i>Margen normal</span><span><i class="l-zona" style="background:${c}"></i>En alerta</span></div>`,
      `<span class="p-seg" role="group" aria-label="Detalle del gráfico"><button data-modo="semanal" class="on">Semanal</button><button data-modo="diario">Diario</button></span>`)}
    ${sec('plan', 'Qué hacer', `
      <div class="p-acciones"><button class="btn pri" data-acc="plan">${ic('chispa', 15)} Aceptar el plan de la IA</button>
        <div class="menu"><button class="btn" data-menu aria-haspopup="true" aria-expanded="false">Otras acciones ${ic('abajo', 14, 2.4)}</button>
          <div class="menu-lista" role="menu"><button role="menuitem" data-acc="asignar">Asignar a la zona ${esc(a.zona)}</button><button role="menuitem" data-acc="correo">Redactar correo al gerente</button><button role="menuitem" data-acc="tarea">Crear tarea suelta</button><button role="menuitem" data-acc="posponer">Posponer 7 días</button><button role="menuitem" data-acc="explicada">Tenía explicación</button></div></div></div>
      <ol class="p-plan">${pasosPlan(plan)}</ol>
      <form class="p-pide" data-replan><label class="oculto" for="rp-${a.alerta_id}">Indicación para la IA</label><input id="rp-${a.alerta_id}" autocomplete="off" maxlength="300" placeholder="Pide un cambio: «el gerente está de vacaciones»…"><button class="btn" type="submit">${ic('chispa', 14)} Rehacer el plan</button></form>`)}
    ${sec('ruido', 'Por qué no es ruido', `<ul class="p-lista">${contexto(a).map(([k, v]) => `<li><span>${k}</span><span>${esc(v)}</span></li>`).join('')}</ul><p class="p-nota">${esc(a.confianza_motivo || '')}</p>`)}
    ${sec('prioridad', 'Por qué tiene esta prioridad', `<div data-desglose></div>
      <details class="p-pesos"><summary>Ajustar los pesos</summary><div class="pesos">${[['wi', 'Euros en juego'], ['ws', 'Severidad'], ['wp', 'Duración']].map(([k, n]) => `<label><span>${n}<b class="num" data-vw="${k}">${E.w[k]}</b></span><input type="range" min="0" max="100" value="${E.w[k]}" data-w="${k}"></label>`).join('')}</div></details>`)}
    ${sec('impacto', 'Impacto', `<div class="p-dos"><div><small class="et">${a.impacto_eur < 0 ? 'Lo que se ha dejado de vender' : 'Lo que se ha vendido de más'}</small><div data-acum></div><div class="p-acum-pie"></div></div>
      ${ab ? `<div class="p-sim${a.impacto_eur > 0 ? ' pos' : ''}"><small class="et">${a.impacto_eur > 0 ? '¿Cuánto suma si se mantiene?' : '¿Cuánto cuesta esperar?'}</small><p>${a.impacto_eur > 0 ? 'Si sigue así durante' : 'Si se corrige dentro de'} <b class="num" data-sim-n>4 semanas</b></p><input type="range" min="1" max="12" value="4" data-sim aria-label="Semanas"><b class="p-sim-v num" data-sim-v></b><small data-sim-d></small></div>`
        : `<div class="p-sim"><small class="et">Cómo terminó</small><p>Duró ${a.dias} días y se cerró el ${fecha(a.t1, true)}. Vigía avisó ${a.td - a.t0} días después de empezar.</p></div>`}</div>`)}
    ${sec('pregunta', 'Pregunta sobre esta alerta', `<div class="p-sug">${['¿Por qué puede ser?', '¿Ha pasado antes aquí?', 'Redacta un correo al gerente'].map(x => `<button class="chip-b" data-pq="${esc(x)}">${esc(x)}</button>`).join('')}</div>
      <form class="p-pide" data-pqf><label class="oculto" for="pq-${a.alerta_id}">Tu pregunta</label><input id="pq-${a.alerta_id}" autocomplete="off" maxlength="400" placeholder="O escribe tu pregunta sobre esta alerta…"><button class="btn" type="submit">${ic('enviar', 14)} Preguntar</button></form><div class="p-resp"></div>`)}
    ${sec('fuentes', 'De dónde sale cada cifra', `<div class="p-fuentes"><p><b>Diferencia.</b> Suma de real − esperado del ${fecha(a.t0)} al ${fecha(a.t1)}: ${eur(a.real_eur)} frente a ${eur(a.esperado_eur)}. <code>prioritize.py · impacto_eur</code></p><p><b>Palanca.</b> Ventas = tickets × ticket medio en el mismo periodo. <code>prioritize.py · palanca</code></p><p><b>Proyección.</b> Desviación actual aplicada a lo habitual de las próximas 4 semanas. <code>prioritize.py · impacto_proyectado_4s</code></p><p><b>Detección.</b> Nivel reciente frente al previo, por día de la semana, confirmado por un segundo modelo. <code>detect.py</code></p></div>`)}
    <div class="p-valor"><b>¿Te ha servido?</b>${[['real', 'Sí, era real'], ['explicada', 'Tenía explicación'], ['falsa', 'Falsa alarma']].map(([k, n]) => `<button class="chip-b ${E.valor[a.alerta_id] === k ? 'on' : ''}" data-val="${k}">${n}</button>`).join('')}</div>
  </div>`;
}
function desglose(host, a) {
  const { wi, ws, wp } = E.w, tt = wi + ws + wp || 1, sc = scoreDe(a);
  const ci = wi * a.comp_impacto / tt, cs = ws * a.severidad / tt, cp = wp * a.persistencia / tt, s = ci + cs + cp || 1;
  const p = [ci / s * sc, cs / s * sc, cp / s * sc];
  host.innerHTML = `<div class="dg-barra"><i style="width:${p[0].toFixed(1)}%;background:var(--d1)"></i><i style="width:${p[1].toFixed(1)}%;background:var(--d2)"></i><i style="width:${p[2].toFixed(1)}%;background:var(--d3)"></i></div>
    <ul class="p-lista"><li><span><i class="dg-c" style="background:var(--d1)"></i>Euros en juego · peso ${wi}</span><b class="num">+${p[0].toFixed(0)}</b></li><li><span><i class="dg-c" style="background:var(--d2)"></i>Severidad · peso ${ws}</span><b class="num">+${p[1].toFixed(0)}</b></li><li><span><i class="dg-c" style="background:var(--d3)"></i>Duración · peso ${wp}</span><b class="num">+${p[2].toFixed(0)}</b></li><li><span><b>Total</b></span><b class="num">${sc} de 100 · prioridad ${nivelTxt(sc)}</b></li></ul>`;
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
    if (!SRV.ia) return;
    api('/api/explicar', { alerta_id: a.alerta_id }).then(r => {
      if (r.origen !== 'ia' || !p.isConnected) return;
      p.dataset.origen = 'ia'; p.classList.remove('escribe'); p.textContent = r.texto;
      const et = $('[data-ia-et]', root); if (et) et.textContent = 'Explicación de la IA · cifras comprobadas';
    }).catch(() => { });
  });
  let modo = 'semanal';
  const pintarG = () => area($('[data-graf]', root), a, { modo, H: 240 });
  requestAnimationFrame(pintarG);
  $$('[data-modo]', root).forEach(b => b.onclick = ev => { ev.stopPropagation(); modo = b.dataset.modo; $$('[data-modo]', root).forEach(x => x.classList.toggle('on', x === b)); pintarG(); });
  const acc = () => { const r = acumulado($('[data-acum]', root), a); $('.p-acum-pie', root).innerHTML = `<span>Hasta ${a.estado === 'abierta' ? 'hoy' : 'el cierre'}: <b class="num">${eur(r.c)}</b></span>${r.proy ? `<span>en 4 semanas: <b class="num">${eur(r.fin)}</b></span>` : ''}`; };
  requestAnimationFrame(acc);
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
  $$('[data-val]', root).forEach(b => b.onclick = () => {
    E.valor[a.alerta_id] = b.dataset.val; $$('[data-val]', root).forEach(x => x.classList.toggle('on', x === b)); sonido();
    if (!SRV.on) return aviso('Gracias: Vigía usará tu valoración para afinar.');
    guardarValor(a, b.dataset.val).then(ok => ok ? aviso('Valoración guardada. Gracias: servirá para afinar Vigía.') : aviso('No se pudo guardar la valoración en el servidor.', null, 'cerrar'));
  });
  const preguntaP = async (q, libre) => { const box = $('.p-resp', root); box.innerHTML = `<div class="p-burbuja"><span class="puntos-esc"><i></i><i></i><i></i></span></div>`; const [R] = await Promise.all([(libre && !SRV.ia ? Promise.resolve({ txt: `Para responder preguntas libres hace falta la IA conectada (vigia servir con una clave configurada). Mientras, esto es lo que Vigía sabe de esta alerta:\n\n${a.explicacion}`, cards: [] }) : responderIA(q, a)), esperar(MOV ? 450 : 0)]); { box.innerHTML = `<div class="p-burbuja"><p style="white-space:pre-line;margin:0">${esc(R.txt)}</p>${R.cards.length ? `<div class="p-cards">${R.cards.map(x => `<button class="chip-b" data-abrir="${x.alerta_id}">${esc(x.restaurante)} · ${esc(x.canal)} · ${eurK(x.impacto_eur)}</button>`).join('')}</div>` : ''}${R.copiar ? `<button class="chip-b" data-copiar>${ic('copiar', 13)} Copiar</button>` : ''}<span class="bm-pie">${ic('ok', 11, 3)} ${pieRespuesta(R)}</span></div>`; box.dataset.origen = R.ia ? 'ia' : 'navegador'; $$('[data-abrir]', box).forEach(x => x.onclick = () => cb.abrir && cb.abrir(x.dataset.abrir)); const cp = $('[data-copiar]', box); if (cp) cp.onclick = async () => { try { await navigator.clipboard.writeText(tr(R.copiar)); aviso('Copiado.'); } catch (e) { aviso('No se pudo copiar desde aquí.', null, 'cerrar'); } }; } };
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

/* ============ Vigía · kit común de los estilos: datos derivados, filtros, plan, tareas, panel, rebobinar, ajustes y rutas.
   Cada estilo pone su composición; aquí no hay maquetación, solo comportamiento y piezas de texto. */
const K = { vel: 0, tema: 'claro', sonido: false, dia: D.hoy, iv: null, verFiltros: false, paso: 0, vista: 'inicio', clave: 'vigia', alCambiar: () => { }, alPesos: () => { } };
function kitCargar(clave, temaDef = 'claro') {
  K.clave = clave; K.tema = temaDef;
  let idi = 'es';
  try { const g = JSON.parse(localStorage.getItem(clave) || '{}'); if (g.tema) K.tema = g.tema; if (g.sonido) E.sonido = true; if (g.idioma) idi = g.idioma; } catch (e) { }
  document.documentElement.dataset.tema = K.tema;
  fijarIdioma(idi, false); i18nObservar();
}
const kitGuardar = () => { try { localStorage.setItem(K.clave, JSON.stringify({ tema: K.tema, sonido: E.sonido, idioma: IDI })); } catch (e) { } };
/* Cambia el idioma: meses y días, textos de las alertas (vienen traducidos desde Python) y, si se pide, repinta */
function fijarIdioma(l, repintar = true) {
  IDI = FECHAS_I18N[l] ? l : 'es'; const f = FECHAS_I18N[IDI];
  MES.splice(0, 12, ...f.mes); MESL.splice(0, 12, ...f.mesl); DSEM.splice(0, 7, ...f.dsem);
  D.top.forEach(a => {
    if (!a._es) a._es = { titulo: a.titulo, explicacion: a.explicacion, recomendacion: a.recomendacion };
    for (const c of ['titulo', 'explicacion', 'recomendacion']) a[c] = IDI === 'es' ? a._es[c] : (a[c + '_' + IDI] || a._es[c]);
  });
  document.documentElement.lang = IDI;
  if (!repintar) return;
  kitGuardar(); i18nRetraducir();
  if ($('#lateral.on')) cerrarAlerta();
  montarRiel(); K.repintar && K.repintar();
}
function cambiarTema(t) { K.tema = t || (K.tema === 'oscuro' ? 'claro' : 'oscuro'); kitGuardar(); vt(() => { document.documentElement.dataset.tema = K.tema; K.alCambiar('tema'); }); }
const varCSS = k => getComputedStyle(document.documentElement).getPropertyValue(k).trim();
const coloresConfeti = () => ['--ac', '--baja', '--sube', '--c4', '--c5'].map(varCSS).filter(Boolean);
const pendientes = () => ABIERTAS.filter(a => !E.hechas.has(a.alerta_id));
const altas = () => ABIERTAS.filter(a => scoreDe(a) >= 60).length;
const partes = a => { const i = a.titulo.indexOf(': '); return i < 0 ? [a.restaurante, a.titulo] : [a.titulo.slice(0, i), a.titulo.slice(i + 2)]; };
const resumenCorto = a => { const p = a.desviacion_actual_pct ?? a.desviacion_pct; return p == null ? pct(a.desviacion_pct) : `${a.direccion === 'caída' ? 'cae' : 'sube'} ${pct(Math.abs(p))}`; };
const fraseIA = a => (a.explicacion || '').split('. ').slice(0, 2).join('. ').replace(/\.?$/, '.');
const KPIS = () => [
  { k: 'alertas', n: ABIERTAS.length, fmt: '', txt: 'alertas abiertas', sub: `${altas()} de prioridad alta`, ic: 'alertas' },
  { k: 'caidas', n: sumCaidas, fmt: 'eurk', txt: 'acumulados en caídas', sub: 'frente a lo habitual', ic: 'baja', cls: 'baja-tx' },
  { k: 'red', n: red4, fmt: 'pct', txt: 'la red en 4 semanas', sub: `${D.rest.length} restaurantes`, ic: 'pulso' },
  { k: 'f1', n: D.met.f1, fmt: 'dec', txt: 'F1 del detector', sub: `precisión ${coma(D.met.p)}`, ic: 'ok' }];
const fmtK = (n, f) => f === 'eurk' ? eurK(n) : f === 'pct' ? pct(n) : f === 'dec' ? coma(n) : String(n);
const LEYENDA_ESC = 'linear-gradient(90deg,var(--baja),color-mix(in oklab,var(--baja) 35%,var(--neutro)),var(--neutro),color-mix(in oklab,var(--sube) 35%,var(--neutro)),var(--sube))';

/* ---------- filtros */
const FILTROS = [['estado', 'Estado', [['abierta', 'Abiertas'], ['cerrada', 'Cerradas']]], ['marca', 'Marca', [['BK', 'Burger King'], ['PLK', 'Popeyes'], ['TH', 'Tim Hortons']]], ['pais', 'País', [['ES', 'España'], ['IT', 'Italia'], ['PT', 'Portugal']]], ['canal', 'Canal', [['Drive', 'Drive'], ['Sala', 'Sala'], ['Todos los canales', 'Total del local']]], ['dir', 'Dirección', [[-1, 'Caen'], [1, 'Suben']]], ['tipo', 'Tipo', [['cambio_nivel', 'Cambio de nivel'], ['cambio_tendencia', 'Cambio de tendencia']]]];
const NOMBRE_F = { estado: v => v === 'abierta' ? 'Abiertas' : 'Cerradas', marca: v => MARCA_N[v], pais: v => PAIS[v], prov: v => v, canal: v => v, dir: v => +v < 0 ? 'Caen' : 'Suben', tipo: tipoTxt, prio: () => 'Prioridad alta' };
const filtrosActivos = () => Object.keys(NOMBRE_F).filter(k => E.filtro[k] != null && E.filtro[k] !== '');
const listaAlertas = () => repuntuar(aplicarFiltro(TOP, E.filtro)).sort((x, y) => (y.a.estado === 'abierta') - (x.a.estado === 'abierta') || y.sc - x.sc);
const filtroOn = (k, v) => String(E.filtro[k]) === String(v);
/* opciones: (k, v, texto, on) → html del botón; envoltorio por grupo: (titulo, html) → html */
function filtrosHTML(boton, grupo) { return FILTROS.map(([k, n, ops]) => grupo(n, ops.map(([v, t]) => boton(k, v, t, filtroOn(k, v))).join(''), k)).join(''); }
function conectarFiltros(root, alCambiar) {
  $$('[data-fk]', root).forEach(b => b.onclick = () => {
    const k = b.dataset.fk, v = k === 'dir' ? +b.dataset.fv : b.dataset.fv; E.filtro[k] = filtroOn(k, v) ? undefined : v; E.filtro.q = '';
    $$(`[data-fk="${k}"]`, root).forEach(x => { const on = filtroOn(k, x.dataset.fv); x.classList.toggle('on', on); x.setAttribute('aria-pressed', on); });
    alCambiar(true);
  });
}
function sincronizarFiltros(root = document) { $$('[data-fk]', root).forEach(x => { const on = filtroOn(x.dataset.fk, x.dataset.fv); x.classList.toggle('on', on); x.setAttribute('aria-pressed', on); }); }
function conectarBusqueda(input, alCambiar) { let tm; input.oninput = () => { clearTimeout(tm); tm = setTimeout(() => { E.filtro = { ...filtroNatural(input.value), q: input.value }; sincronizarFiltros(); alCambiar(true); }, 220); }; }
function conectarQuitar(root, alCambiar) { $$('[data-quita]', root).forEach(b => b.onclick = () => { if (b.dataset.quita === '*') E.filtro = {}; else delete E.filtro[b.dataset.quita]; E.filtro.q = ''; alCambiar(false, true); }); }

/* ---------- plan y tareas */
function aceptarPlan(a) {
  planIA(a).forEach((p, k) => nuevaTarea(a, p.t, k === 0 ? 'hecho' : 'pend')); E.hechas.add(a.alerta_id); sonido();
  aviso('Plan aceptado: 3 tareas en tu bandeja', () => { E.hechas.delete(a.alerta_id); E.tareas = E.tareas.filter(t => t.alerta !== a.alerta_id); K.alCambiar('plan'); });
  K.alCambiar('plan');
}
function avanzarTarea(id, estado) {
  const t = E.tareas.find(x => x.id === id); if (!t) return; t.estado = estado; sonido('ok'); const p = progresoTareas();
  if (estado === 'hecho') { aviso(`Hecha · ${p.h} de ${p.n}`); if (p.h === p.n) { confeti(coloresConfeti()); sonido('fin'); aviso('¡Bandeja al día!', null, 'chispa'); } }
  K.alCambiar('tarea');
}
const tareasDe = estado => E.tareas.filter(t => t.estado === estado);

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

/* ---------- rebobinar: controla un mapa (y lo que quiera el estilo) día a día */
/* Calendario propio (el del navegador no se integra con el estilo): mes a mes, lunes primero, solo días con datos.
   Se abre sobre el botón de la fecha; Esc o un clic fuera lo cierran; las flechas mueven el día. */
function calendario(host, boton, o) {
  if (!host.hidden) return cerrarCal();
  let vis = dt(o.dia); vis = new Date(Date.UTC(vis.getUTCFullYear(), vis.getUTCMonth(), 1));
  const idx = d => Math.round((d - F0) / 864e5), dMin = dt(o.min), dMax = dt(o.max);
  const pintar = foco => {
    const y = vis.getUTCFullYear(), mm = vis.getUTCMonth(), n = new Date(Date.UTC(y, mm + 1, 0)).getUTCDate(), pre = (vis.getUTCDay() + 6) % 7;
    const ant = new Date(Date.UTC(y, mm, 0)) >= dMin, sig = new Date(Date.UTC(y, mm + 1, 1)) <= dMax;
    let dias = '<span></span>'.repeat(pre);
    for (let d = 1; d <= n; d++) {
      const i = idx(Date.UTC(y, mm, d)), fuera = i < o.min || i > o.max;
      dias += `<button type="button" class="${i === o.dia ? 'on ' : ''}${i === D.hoy ? 'hoy' : ''}" data-cd="${i}" ${fuera ? 'disabled' : ''} tabindex="${i === (foco ?? o.dia) ? 0 : -1}" aria-label="${d} ${MESL[mm]} ${y}"${i === o.dia ? ' aria-current="date"' : ''}>${d}</button>`;
    }
    host.innerHTML = `<div class="cal-cab"><button type="button" class="cal-nav" data-cm="-1" aria-label="Mes anterior" ${ant ? '' : 'disabled'}>${ic('izq', 15, 2.4)}</button><b>${MESL[mm]} ${y}</b><button type="button" class="cal-nav" data-cm="1" aria-label="Mes siguiente" ${sig ? '' : 'disabled'}>${ic('dcha', 15, 2.4)}</button></div>
      <div class="cal-sem" aria-hidden="true">${FECHAS_I18N[IDI].ini.map(x => `<span>${x}</span>`).join('')}</div><div class="cal-dias">${dias}</div>
      <div class="cal-pie"><button type="button" class="chip-b" data-cd="${o.max}">Hoy</button></div>`;
    $$('[data-cm]', host).forEach(b => b.onclick = ev => { ev.stopPropagation(); vis = new Date(Date.UTC(y, mm + +b.dataset.cm, 1)); pintar(); });
    $$('[data-cd]', host).forEach(b => b.onclick = ev => { ev.stopPropagation(); o.alElegir(+b.dataset.cd); o.dia = +b.dataset.cd; cerrarCal(); });
    if (foco != null) { const f = $(`[data-cd="${foco}"]:not(.chip-b)`, host); f && f.focus(); }
  };
  const tecla = ev => {
    if (ev.key === 'Escape') { ev.stopPropagation(); cerrarCal(); boton.focus(); return; }
    const paso = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }[ev.key], b = ev.target.closest('[data-cd]');
    if (!paso || !b) return; ev.preventDefault();
    const i = Math.max(o.min, Math.min(o.max, +b.dataset.cd + paso)), d = dt(i);
    if (d.getUTCMonth() !== vis.getUTCMonth()) vis = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), 1));
    pintar(i);
  };
  const fuera = ev => { if (!host.contains(ev.target) && ev.target !== boton) cerrarCal(); };
  function cerrarCal() { host.hidden = true; host.innerHTML = ''; boton.setAttribute('aria-expanded', 'false'); host.removeEventListener('keydown', tecla); document.removeEventListener('click', fuera); }
  host.hidden = false; boton.setAttribute('aria-expanded', 'true'); pintar(o.dia);
  host.addEventListener('keydown', tecla); setTimeout(() => document.addEventListener('click', fuera));
}
/* días por segundo: ×1 = 1, ×2 = 2, ×4 = 4 */
const VELOCIDADES = [['×1', 1000], ['×2', 500], ['×4', 250]];
function rebobinador(o) {
  const dMin = D.semA[0];
  const fijar = dia => {
    K.dia = dia; const w = D.semA.findIndex(a => dia >= a && dia <= a + 6), ww = w < 0 ? D.semA.length - 1 : w, ab = abiertasEn(dia), ids = new Set(ab.map(x => x.rid)), hoy = dia === D.hoy;
    if (o.mapa) { const m = o.mapa(); if (m) { m.set('valorReg', hoy ? (g => g.m4) : (g => g.v[ww])); m.set('valorLoc', hoy ? (r => r.m4) : (r => (D.mat.find(f => f.id === r.id) || { v: [] }).v[ww])); m.set('abReg', g => g.locales.some(r => ids.has(r.id))); m.set('abLoc', r => ids.has(r.id)); } }
    o.alFijar && o.alFijar({ dia, hoy, semana: ww, abiertas: ab.sort((x, y) => y.sc - x.sc), red: D.sem[ww], fecha: (hoy ? 'Hoy · ' : '') + DSEM[dt(dia).getUTCDay()] + ' ' + fecha(dia) + ' ' + dt(dia).getUTCFullYear() });
  };
  const parar = () => { clearInterval(K.iv); K.iv = null; o.alParar && o.alParar(); };
  const arrancar = () => { clearInterval(K.iv); K.iv = setInterval(() => { const d = Math.min(D.hoy, K.dia + 1); fijar(d); if (d >= D.hoy) parar(); }, VELOCIDADES[K.vel][1]); };
  const play = () => { if (K.iv) return parar(); if (K.dia >= D.hoy) fijar(dMin); o.alPlay && o.alPlay(); arrancar(); };
  const velocidad = () => { K.vel = (K.vel + 1) % VELOCIDADES.length; if (K.iv) arrancar(); return VELOCIDADES[K.vel][0]; };
  const mover = n => { parar(); fijar(Math.max(dMin, Math.min(D.hoy, K.dia + n))); };
  return { fijar, play, parar, velocidad, mover, dMin };
}
const porMarca = () => ['BK', 'PLK', 'TH'].map(k => { const rs = D.rest.filter(r => r.m === k); return { k, n: MARCA_N[k], locales: rs.length, v: media(rs.map(r => r.m4)), ab: ABIERTAS.filter(a => a.marca === MARCA_N[k]).length }; });

/* ---------- semana a semana: datos para que cada estilo los dibuje como quiera */
const SEMANAS = () => D.sem.map((p, i) => ({ i, p, desde: D.semA[i], vendido: D.semR[i], ultima: i >= D.sem.length - 4 }));
const tipSemana = i => `<b>Semana del ${fecha(D.semA[i])}</b><br>${eur(D.semR[i])} vendidos<br>${pct(D.sem[i])} frente a lo habitual`;
function semanasBarras(host, H = 160, o = {}) {
  const W = Math.max(160, host.clientWidth || 300), izq = o.izq ?? 34, n = D.sem.length, top = [1, 2, 3, 4, 5, 8, 10, 15, 20, 30].find(t => t >= Math.max(...D.sem.map(Math.abs)) * 1.1) || 40;
  const Y = v => 8 + (top - v) / (2 * top) * (H - 26), bw = (W - izq) / n, ult = n - 4;
  let s = ''; [top, 0, -top].forEach(v => s += `<line x1="${izq}" x2="${W}" y1="${Y(v)}" y2="${Y(v)}" class="${v ? 'sb-rej' : 'sb-cero'}"/><text class="eje" x="${izq - 6}" y="${Y(v) + 4}" text-anchor="end">${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v)}${v ? ' %' : ''}</text>`);
  let mesAnt = -1; D.semA.forEach((d, i) => { const m = dt(d).getUTCMonth(); if (m !== mesAnt) { mesAnt = m; s += `<text class="eje" x="${izq + i * bw + 1}" y="${H}">${mes(d)}</text>`; } });
  D.sem.forEach((p, i) => { const y = p >= 0 ? Y(p) : Y(0), h = Math.max(1, Math.abs(Y(p) - Y(0))); s += `<rect class="bar ${p < 0 ? 'b-baja' : 'b-sube'}${i >= ult ? ' ult' : ''}" data-i="${i}" x="${(izq + i * bw + 1.5).toFixed(1)}" y="${y.toFixed(1)}" width="${Math.max(2, bw - 3).toFixed(1)}" height="${h.toFixed(1)}" rx="${o.rx ?? 2}" style="transform-origin:${p >= 0 ? 'bottom' : 'top'};animation-delay:${i * 14}ms"/>`; });
  if (o.ultimas !== false) s += `<rect x="${izq + ult * bw}" y="2" width="${(n - ult) * bw}" height="${H - 18}" class="sb-ult" rx="4"/><text class="eje" x="${W - 6}" y="16" text-anchor="end">últimas 4</text>`;
  host.innerHTML = `<div class="semanas"><svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="Ventas de toda la red por semana frente a lo habitual">${s}</svg></div>`;
  hoverBarras(host);
}
function hoverBarras(host) {
  host.onpointermove = ev => { let b = ev.target.closest('[data-i]');
    /* toda la columna de la semana responde, no solo la barra (en semanas tranquilas es diminuta) */
    if (!b) b = $$('[data-i]', host).find(x => { const r = x.getBoundingClientRect(); return ev.clientX >= r.left - 1.5 && ev.clientX <= r.right + 1.5; }); $$('[data-i]', host).forEach(x => x.classList.toggle('apagada', !!b && x !== b)); if (!b) return tip.fuera(); tip.ver(tipSemana(+b.dataset.i), ev.clientX, ev.clientY); };
  host.onpointerleave = () => { tip.fuera(); $$('[data-i]', host).forEach(x => x.classList.remove('apagada')); };
}

/* ---------- ajustes y guía */
function prefsHTML(fila) {
  return [fila('Tema oscuro', 'Para salas con poca luz', `<button class="sw" role="switch" aria-checked="${K.tema === 'oscuro'}" data-sw="tema" aria-label="Tema oscuro"></button>`),
  fila('Sonido al completar', 'Un tono suave al asignar o terminar', `<button class="sw" role="switch" aria-checked="${E.sonido}" data-sw="sonido" aria-label="Sonido"></button>`),
  fila('Idioma', 'Interfaz, alertas y asistente', `<span class="idiomas" role="radiogroup" aria-label="Idioma">${IDIOMAS.map(([k, n]) => `<button type="button" role="radio" data-idi="${k}" aria-checked="${IDI === k}" lang="${k}">${n}</button>`).join('')}</span>`),
  fila('Pesos de la prioridad', `€ ${E.w.wi} · severidad ${E.w.ws} · duración ${E.w.wp}`, `<button class="btn" data-pesos-def>Restablecer</button>`)].join('');
}
const GUIA = [
  ['Cómo leer una alerta', 'Cada alerta resume qué pasa en una frase, cómo va su serie frente a lo habitual y su prioridad (de 0 a 100). Al abrirla, el índice de arriba te lleva a cada sección: resumen, ventas, qué hacer, por qué no es ruido, prioridad, impacto y fuentes. Cualquier sección se pliega pulsando su título.'],
  ['Qué significa la prioridad', 'Combina los euros en juego, lo rara que es la desviación para ese local y cuántos días dura. Puedes cambiar el peso de cada una en la sección «Prioridad» de cualquier alerta y todo se reordena.'],
  ['El plan de la IA y las tareas', 'Cada alerta trae un plan de tres pasos. Al aceptarlo, los pasos pasan a Tareas, donde los avanzas de «Pendiente» a «Hecho».'],
  ['Buscar y filtrar', 'Escribe como hablas: «BK de Madrid que caen», «drive abiertas», «Sevilla». También puedes abrir los filtros y combinarlos.'],
  ['El asistente', 'El círculo de abajo a la derecha. Púlsalo (o pulsa /) y pregunta. Si escribes una frase sin interrogación, filtra las alertas por ti.'],
  ['La red y los 1.300 locales', 'El mapa agrupa los locales por región; al pulsar una, se acerca a sus locales. La tabla por niveles se despliega: país, región y local. «Rebobinar» reproduce cómo habría avisado Vigía día a día.'],
  ['Atajos', '/ abre el asistente · Esc cierra paneles.']];
function conectarPrefs(root, rehacer) {
  $$('[data-sw]', root).forEach(b => b.onclick = () => { const on = b.getAttribute('aria-checked') !== 'true'; b.setAttribute('aria-checked', on); if (b.dataset.sw === 'tema') cambiarTema(on ? 'oscuro' : 'claro'); else { E.sonido = on; sonido(); kitGuardar(); } });
  $$('[data-idi]', root).forEach(b => b.onclick = () => { if (b.dataset.idi === IDI) return; $$('[data-idi]', root).forEach(x => x.setAttribute('aria-checked', x === b)); fijarIdioma(b.dataset.idi); });
  const p = $('[data-pesos-def]', root); if (p) p.onclick = () => { E.w = { wi: 50, ws: 30, wp: 20 }; aviso('Pesos restablecidos'); rehacer && rehacer(); };
}

/* ---------- degradados y tramas compartidos (con colores del estilo) */
function defsSVG() {
  document.body.insertAdjacentHTML('afterbegin', `<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
    <linearGradient id="gradAnillo" x1="0" y1="0" x2="1" y2="1"><stop offset="0" style="stop-color:var(--ring1)"/><stop offset=".5" style="stop-color:var(--ring2)"/><stop offset="1" style="stop-color:var(--ring3)"/></linearGradient>
    <linearGradient id="gSube" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style="stop-color:var(--g-sube1)"/><stop offset="1" style="stop-color:var(--g-sube2)"/></linearGradient>
    <linearGradient id="gBaja" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style="stop-color:var(--g-baja1)"/><stop offset="1" style="stop-color:var(--g-baja2)"/></linearGradient>
    <pattern id="pPropios" width="5" height="5" patternUnits="userSpaceOnUse"><circle cx="2.5" cy="2.5" r="1.15" class="pt1"/></pattern>
    <pattern id="pOtros" width="5" height="5" patternUnits="userSpaceOnUse"><circle cx="2.5" cy="2.5" r=".95" class="pt2"/></pattern></defs></svg>`);
}

/* ---------- rutas, asistente y teclado */
let BOT;
const preguntar = q => BOT.preguntar(q);
function montarApp(o) {
  defsSVG();
  K.alCambiar = o.alCambiar || (() => { }); K.alPesos = o.alPesos || (() => { });
  BOT = montarBot({ nombre: 'Vigía', abrir: id => { BOT.cerrar(); abrirAlerta(id); }, filtrar: (f, q) => { E.filtro = { ...f, q }; if (K.vista !== 'alertas') location.hash = 'alertas'; else o.rutas.alertas(); return true; } });
  const ir = () => {
    const v = location.hash.slice(1), nueva = o.rutas[v] ? v : 'inicio', antes = K.vista; K.vista = nueva; tip.fuera();
    if (K.iv && nueva !== 'red' && !o.rebobinarEnTodas) { clearInterval(K.iv); K.iv = null; }
    o.alRuta && o.alRuta(nueva, antes);
    o.rutas[nueva]();
    if (antes !== nueva && !o.sinScroll) window.scrollTo({ top: 0, behavior: 'instant' });
  };
  $('#velo') && ($('#velo').onclick = () => cerrarAlerta());
  addEventListener('keydown', ev => { if (ev.key === 'Escape') cerrarAlerta(); });
  addEventListener('hashchange', ir);
  K.repintar = ir;
  o.antes && o.antes();
  ir();
  return ir;
}

/* ============ Vigía · Cristal: ventanas de cristal en un paisaje con profundidad (Espacial), con el color de Prisma
   y círculos allí donde ayudan a leer (Órbita). El mapa manda en la portada. Todo el texto, el de siempre. */
kitCargar('vigia-cristal');
const VISTAS = [['inicio', 'Hoy', 'inicio'], ['alertas', 'Alertas', 'alertas'], ['red', 'La red', 'red'], ['tareas', 'Tareas', 'tareas']];
let MAPA, REB, SIM = 4;
const rad = g => g * Math.PI / 180, pol = (r, g) => [r * Math.cos(rad(g - 90)), r * Math.sin(rad(g - 90))];
const arcoD = (r, g0, g1) => { const [x0, y0] = pol(r, g0), [x1, y1] = pol(r, g1); return `M${x0.toFixed(1)} ${y0.toFixed(1)}A${r} ${r} 0 ${g1 - g0 > 180 ? 1 : 0} 1 ${x1.toFixed(1)} ${y1.toFixed(1)}`; };
const entre = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const consulta = r => preguntar('¿Cómo va ' + r.n + '?');
/* repinta una vista sin repetir su animación de entrada */
const rehacer = fn => { const m = $('#vista'); m.classList.remove('vista-entra'); fn(m); };

/* ---------- riel de secciones: se monta una vez y solo cambia de estado, para que el indicador se deslice */
function montarRiel() {
  $('#riel').innerHTML = `<a class="logo" href="#inicio" aria-label="Vigía · Hoy"><span class="logo-svg" data-sin-traducir></span></a>
    <div class="grupo"><i class="ind" aria-hidden="true"></i>${VISTAS.map(([k, n, i]) => `<a href="#${k}" data-v="${k}"><span class="ic">${ic(i, 20, 2)}</span><span class="t">${n}</span><span class="n" hidden></span></a>`).join('')}</div>
    <span class="sep"></span>
    <button type="button" class="ib" id="b-tema"><span class="ic"></span><span class="t"></span></button>
    <a href="#ajustes" class="ib" data-v="ajustes"><span class="ic">${ic('ajustes', 19)}</span><span class="t">Ajustes y ayuda</span></a>`;
  $('#riel .logo-svg').appendChild(LOGO.fijo());
  $('#b-tema').onclick = () => cambiarTema();
  actualizarRiel();
}
function actualizarRiel() {
  const ab = pendientes().length, tp = progresoTareas();
  $$('#riel [data-v]').forEach(a => { const on = a.dataset.v === K.vista; a.classList.toggle('on', on); on ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'); });
  const nA = $('#riel [data-v=alertas] .n'), nT = $('#riel [data-v=tareas] .n');
  nA.hidden = !ab; nA.textContent = ab; nT.hidden = !tp.n; nT.textContent = `${tp.h}/${tp.n}`; nT.classList.add('ok');
  $('#b-tema .ic').innerHTML = ic(K.tema === 'oscuro' ? 'sol' : 'luna', 19); $('#b-tema .t').textContent = K.tema === 'oscuro' ? 'Tema claro' : 'Tema oscuro';
  moverInd();
}
function moverInd() {
  const on = $('#riel .grupo a.on'), ind = $('#riel .ind'); if (!ind) return;
  ind.classList.toggle('fuera', !on); if (!on) return;
  /* en móvil el riel es una barra horizontal abajo: el indicador se desliza de lado */
  const horizontal = getComputedStyle(on.parentNode).flexDirection === 'row';
  ind.style.translate = horizontal ? `${on.offsetLeft}px 0` : `0 ${on.offsetTop}px`;
  ind.style.width = horizontal ? on.offsetWidth + 'px' : '';
}

/* ---------- barra flotante: buscar y filtrar desde cualquier vista */
function pintarOrnamento() {
  const act = filtrosActivos(), q = $('#oq')?.value ?? (E.filtro.q || '');
  $('#barra-o').innerHTML = `<span class="lupa">${ic('lupa', 19)}</span>${act.length ? `<span class="act">${act.map(k => `<span>${esc(NOMBRE_F[k](E.filtro[k]))}<button type="button" data-quita="${k}" aria-label="Quitar ${esc(NOMBRE_F[k](E.filtro[k]))}">${ic('cerrar', 10, 3)}</button></span>`).join('')}</span>` : ''}
    <label class="oculto" for="oq">Buscar alertas</label><input id="oq" autocomplete="off" placeholder="Busca o filtra: «BK de Madrid que caen», «drive abiertas»…">
    <button type="button" class="ib" id="b-filt" aria-expanded="${K.verFiltros}" aria-controls="panel-f" aria-label="Filtros">${ic('filtro', 18)}${act.length ? '<i class="pt"></i>' : ''}</button>`;
  const inp = $('#oq'); inp.value = q;
  conectarBusqueda(inp, () => { const f = document.activeElement === inp, p = inp.selectionStart; pintarOrnamento(); if (f) { $('#oq').focus(); $('#oq').setSelectionRange(p, p); } alFiltrar(); });
  conectarQuitar($('#barra-o'), () => { sincronizarFiltros(); pintarOrnamento(); alFiltrar(); });
  $('#b-filt').onclick = ev => { ev.stopPropagation(); verFiltros(!K.verFiltros); };
}
function verFiltros(on) { K.verFiltros = on; $('#panel-f').classList.toggle('on', on); $('#b-filt')?.setAttribute('aria-expanded', on); }
function pintarFiltros() {
  $('#filtros').innerHTML = filtrosHTML((k, v, t, on) => `<button type="button" class="chip-b ${on ? 'on' : ''}" data-fk="${k}" data-fv="${v}" aria-pressed="${on}">${t}</button>`, (n, ops) => `<div class="fg"><h4>${n}</h4><div class="ops">${ops}</div></div>`);
  conectarFiltros($('#filtros'), () => { pintarOrnamento(); alFiltrar(); });
}
function alFiltrar() { if (K.vista !== 'alertas') location.hash = 'alertas'; else pintarMosaico(true); }

/* ---------- piezas circulares */
function gauge(o) {
  const r = 62, g0 = -135, g1 = 135, L = rad(g1 - g0) * r, f = entre(o.f);
  let extra = '';
  if (o.marca != null) {
    const [x, y] = pol(r, g0 + (g1 - g0) * entre(o.marca)), [ax, ay] = pol(r + 2, g0), [bx, by] = pol(r + 2, g1);
    extra = `<circle class="marca" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="9"/><text class="ext" x="${(ax + 4).toFixed(0)}" y="${(ay + 24).toFixed(0)}">${o.ext[0]}</text><text class="ext" x="${(bx - 4).toFixed(0)}" y="${(by + 24).toFixed(0)}">${o.ext[1]}</text>`;
  }
  return `<div class="gauge${o.peq ? ' peq' : ''}"><div class="g-c"><svg viewBox="-80 -80 160 160" aria-hidden="true"><path class="pista" d="${arcoD(r, g0, g1)}"/>
      <path class="arco" d="${arcoD(r, g0, g1)}" stroke="${o.col}" stroke-dasharray="${L.toFixed(1)}" stroke-dashoffset="${o.marca != null ? 0 : L.toFixed(1)}" data-off="${o.marca != null ? 0 : (L * (1 - f)).toFixed(1)}"/>${extra}</svg>
      <b class="num ${o.cls || ''}${String(o.fmt === 'texto' ? o.n : fmtK(o.n, o.fmt)).length > 5 ? ' largo' : ''}" ${o.sinContar ? '' : `data-cuenta="${o.n}" data-fmt="${o.fmt || ''}"`}>${o.fmt === 'texto' ? o.n : fmtK(o.n, o.fmt)}</b></div><span class="g-t"><small>${o.txt}</small><em>${o.sub || ''}</em></span></div>`;
}
const animarGauges = root => requestAnimationFrame(() => setTimeout(() => $$('.gauge .arco', root).forEach(a => a.style.strokeDashoffset = a.dataset.off), 80));
function dialSim(host) {
  const r = 104, g0 = -140, g1 = 140, aDe = n => g0 + (n - 1) / 11 * (g1 - g0);
  host.innerHTML = `<svg viewBox="-140 -140 280 280"><path class="pista" d="${arcoD(r, g0, g1)}"/><path class="lleno"/>
    ${[1, 4, 8, 12].map(k => { const [x, y] = pol(r + 34, aDe(k)); return `<text class="mk" x="${x.toFixed(0)}" y="${(y + 4).toFixed(0)}">${k}</text>`; }).join('')}
    <text class="v" y="6"></text><text class="s" y="32"></text><circle class="tiro" r="15" tabindex="0" role="slider" aria-label="Semanas sin actuar" aria-valuemin="1" aria-valuemax="12"/></svg>`;
  const ll = $('.lleno', host), t = $('.tiro', host), v = $('.v', host), s = $('.s', host);
  /* se actualiza en sitio: el tirador no se recrea y el arrastre va fino */
  const pinta = () => {
    const a = aDe(SIM), [hx, hy] = pol(r, a);
    ll.setAttribute('d', arcoD(r, g0, a + .01)); t.setAttribute('cx', hx.toFixed(1)); t.setAttribute('cy', hy.toFixed(1));
    v.textContent = eur(ritmoCaidas * SIM); s.textContent = `si siguen ${SIM} ${SIM === 1 ? 'semana' : 'semanas'}`;
    t.setAttribute('aria-valuenow', SIM); t.setAttribute('aria-valuetext', `${SIM} semanas: ${eur(ritmoCaidas * SIM)}`);
  };
  t.onkeydown = ev => { const d = ['ArrowRight', 'ArrowUp'].includes(ev.key) ? 1 : ['ArrowLeft', 'ArrowDown'].includes(ev.key) ? -1 : 0; if (!d) return; ev.preventDefault(); SIM = entre(SIM + d, 1, 12); pinta(); };
  const desde = ev => { const b = host.getBoundingClientRect(), x = ev.clientX - b.left - b.width / 2, y = ev.clientY - b.top - b.height / 2; let g = Math.atan2(y, x) * 180 / Math.PI + 90; if (g > 180) g -= 360; g = entre(g, g0, g1); const n = Math.round((g - g0) / (g1 - g0) * 11) + 1; if (n !== SIM) { SIM = n; pinta(); } };
  let arr = false; host.onpointerdown = ev => { arr = true; host.classList.add('arrastra'); host.setPointerCapture(ev.pointerId); desde(ev); }; host.onpointermove = ev => arr && desde(ev); host.onpointerup = host.onpointercancel = () => { arr = false; host.classList.remove('arrastra'); };
  pinta();
}
function anillosTareas(tam = 200) {
  const { n, h } = progresoTareas(), cu = tareasDe('curso').length, pe = tareasDe('pend').length;
  const ring = (r, v, col, k) => { const c = 2 * Math.PI * r; return `<circle class="pista" r="${r}"/><circle class="a" r="${r}" stroke="${col}" stroke-dasharray="${c.toFixed(1)}" stroke-dashoffset="${c.toFixed(1)}" data-off="${(c * (1 - (n ? v / n : 0))).toFixed(1)}" transform="rotate(-90)" style="transition-delay:${k * 120}ms"/>`; };
  return `<svg class="anillos3" width="${tam}" height="${tam}" viewBox="-110 -110 220 220" role="img" aria-label="${h} de ${n} tareas hechas, ${cu} en curso, ${pe} pendientes">${ring(94, h, 'var(--ok-tx)', 0)}${ring(74, cu, 'var(--ac)', 1)}${ring(54, pe, 'var(--tx3)', 2)}<text class="c1" y="9">${n ? `${h}/${n}` : '0'}</text><text class="c2" y="30">${n ? 'hechas' : 'tareas'}</text></svg>`;
}
const animarAnillos = root => requestAnimationFrame(() => setTimeout(() => $$('.anillos3 .a', root).forEach(a => a.style.strokeDashoffset = a.dataset.off), 60));
const leyTareas = () => `<div class="ley3"><span><i style="background:var(--ok-tx)"></i>Hechas · ${tareasDe('hecho').length}</span><span><i style="background:var(--ac)"></i>En curso · ${tareasDe('curso').length}</span><span><i style="background:var(--tx3)"></i>Pendientes · ${tareasDe('pend').length}</span></div>`;

/* ---------- Hoy: el mapa manda; cifras en círculo al lado; briefing en baraja */
function vInicio(m) {
  const pend = pendientes(), tot4 = Math.abs(sumCaidas) + Math.abs(ritmoCaidas * 4);
  m.innerHTML = `<header class="saludo-e"><div><span class="eti">${ic('reloj', 12)} Datos hasta el ${fecha(D.hoy, true)} · ${D.rest.length} restaurantes · sintéticos</span>
      <h1 class="saludo">Buenos días. <span class="realce">${pend.length ? `Hoy hay ${pend.length} ${pend.length === 1 ? 'cosa' : 'cosas'} que mirar.` : 'La bandeja está al día.'}</span></h1></div>
      <div class="acc"><button class="btn pri" id="b-brief">${ic('chispa', 15)} Empezar el briefing</button><a class="btn" href="#red">Abrir la red ${ic('dcha', 14, 2.2)}</a></div></header>
    <div class="fila-heroe">
      <section class="ventana v-mapa" aria-label="Mapa de la red"><div class="mapa-lienzo" id="mapa-i"></div>
        <div class="ley-flota abajo"><span class="esc"><small>cae</small><i style="background:${LEYENDA_ESC}"></i><small>sube</small></span><span><i class="pul"></i>alerta abierta</span><span>tamaño = nº de locales</span></div>
        <p class="pista-m">Las regiones que laten tienen alertas abiertas. Pulsa una para acercarte.</p><span class="asa" aria-hidden="true"></span></section>
      <section class="ventana v-cifras" aria-label="Hoy en cifras"><h2 class="h2">Hoy en cifras</h2><div class="gauges">
        ${gauge({ n: ABIERTAS.length, txt: 'alertas abiertas', sub: `${altas()} de prioridad alta`, f: altas() / Math.max(1, ABIERTAS.length), col: 'url(#gradAnillo)' })}
        ${gauge({ n: sumCaidas, fmt: 'eurk', cls: 'baja-tx', txt: 'acumulados en caídas', sub: `de ${eurK(-tot4)} si siguen 4 semanas`, f: Math.abs(sumCaidas) / Math.max(1, tot4), col: 'url(#gBajaH)' })}
        ${gauge({ n: red4, fmt: 'pct', txt: 'la red en 4 semanas', sub: 'frente a lo habitual', f: 1, col: 'url(#gEsc)', marca: (red4 + 5) / 10, ext: ['−5', '+5'] })}
        ${D.met.f1 == null ? gauge({ n: '—', fmt: 'texto', sinContar: true, txt: 'F1 del detector', sub: 'sin etiquetas para medirlo', f: 0, col: 'url(#gOk)' }) : gauge({ n: D.met.f1, fmt: 'dec', txt: 'F1 del detector', sub: `precisión ${coma(D.met.p)}`, f: D.met.f1, col: 'url(#gOk)' })}</div></section>
    </div>
    <section class="ventana v-brief" id="guia" aria-label="Briefing de hoy"></section>
    <div class="fila3">
      <section class="ventana"><div class="cab-v"><h2 class="h2">Semana a semana</h2><span class="sub">toda la red frente a lo habitual</span></div><div id="sem"></div></section>
      <section class="ventana v-sim"><h2 class="h2">¿Y si no hacemos nada?</h2><p class="sub">Gira el dial: semanas sin actuar sobre las ${caidasAb.length} caídas abiertas.</p><div class="dial" id="dial"></div><p class="sub pie">más, sobre los <b>${eur(sumCaidas)}</b> ya perdidos</p></section>
      <section class="ventana" id="t-mini"></section>
    </div>
    <section class="ventana"><div class="cab-v"><h2 class="h2">Pulso por país</h2><span class="sub">despliega un país para ver sus regiones</span></div><div id="mz" class="matriz-pulso"></div></section>`;
  contar($('.v-cifras', m)); animarGauges(m);
  MAPA = mapaRed($('#mapa-i', m), { alLocal: consulta });
  pintarGuia(); pintarTareasMini(); dialSim($('#dial', m));
  requestAnimationFrame(() => semanasBarras($('#sem', m), 240, { izq: 34, rx: 3 }));
  matrizNiveles($('#mz', m), { abiertos: [], alLocal: consulta });
  $('#b-brief', m).onclick = () => $('#guia').scrollIntoView({ behavior: MOV ? 'smooth' : 'auto', block: 'start' });
}
function pintarTareasMini() {
  const h = $('#t-mini'); if (!h) return; const { n, h: hh } = progresoTareas();
  h.innerHTML = `<div class="cab-v"><h2 class="h2">Tu bandeja de tareas</h2><a class="enl" href="#tareas">Abrir ${ic('dcha', 13, 2.4)}</a></div>
    <div class="t-mini">${anillosTareas(180)}<div>${n ? leyTareas() + `<p class="sub">${hh === n ? '¡Todo hecho! Buen trabajo.' : `${n - hh} por hacer.`}</p>` : '<p class="sub">Aún no hay tareas. Acepta el plan de la IA en el briefing y sus pasos aparecerán aquí.</p>'}</div></div>`;
  animarAnillos(h);
}

/* ---------- briefing: una baraja que no se acaba. La carta vista pasa al final del mazo; la siguiente avanza. */
const GUIA_N = () => ABIERTAS.length + 1;               /* las alertas abiertas y una carta de resumen */
function cartaHTML(k) {
  const L = ABIERTAS, n = L.length;
  if (k < n) {
    const a = L[k], hecho = E.hechas.has(a.alerta_id), sc = scoreDe(a);
    return `<article class="carta-b" data-k="${k}"><span class="ojeada">${k + 1} de ${n} · ${esc(a.titulo)}</span>
      <div class="c-txt"><span class="num-paso">${k + 1} de ${n} · prioridad ${nivelTxt(sc)} · ${sc}</span><h3>${esc(a.titulo)}</h3><p>${esc(fraseIA(a))}</p>
        <div class="acc">${hecho ? `<span class="chip ok">${ic('ok', 12, 3)} Plan aceptado</span>` : `<button type="button" class="btn pri" data-plan="${a.alerta_id}">${ic('chispa', 15)} Aceptar el plan</button>`}<button type="button" class="btn" data-ver="${a.alerta_id}">Ver todo el detalle</button></div></div>
      <div class="c-graf" data-g="${a.alerta_id}"></div></article>`;
  }
  const { n: tn, h } = progresoTareas(), pc = Math.round(L.filter(a => E.hechas.has(a.alerta_id)).length / Math.max(1, n) * 100);
  return `<article class="carta-b fin" data-k="${k}"><span class="ojeada">Resumen del briefing</span>
    <div class="c-txt"><span class="num-paso">Resumen</span><h3>Has repasado las ${n} alertas abiertas.</h3><p>${tn ? `Tienes ${tn - h} tareas pendientes en la bandeja.` : 'Si aceptas el plan de alguna, sus pasos irán a la bandeja de tareas.'} El resto de la red está en su nivel (${pct(red4)} en cuatro semanas). La baraja vuelve a empezar.</p>
      <div class="acc"><a class="btn pri" href="#tareas">Ir a tareas</a><button type="button" class="btn" data-ir="0">Volver a la primera</button></div></div>
    <div class="c-graf fin-g">${anillo(pc, 170, 14, 'url(#gradAnillo)').replace(/<b>(\d+)<\/b>/, '<b>$1%</b>')}<small>planes aceptados</small></div></article>`;
}
function pintarGuia() {
  const g = $('#guia'); if (!g) return; const N = GUIA_N(); K.paso = ((K.paso % N) + N) % N;
  g.innerHTML = `<div class="guia-cab"><span class="spot-ia">${ic('chispa', 16)}</span><div><h2 class="h2">Briefing de hoy</h2><span class="sub">Preparado por la IA · ${ABIERTAS.length} alertas abiertas, de más a menos prioritaria. Pasa la carta y va al final del mazo.</span></div>
      <div class="nav-b"><button type="button" class="ib" data-mov="-1" aria-label="Carta anterior">${ic('izq', 16, 2.4)}</button><div class="pasos-d">${Array.from({ length: N }, (_, k) => `<button type="button" data-ir="${k}" aria-label="${k < N - 1 ? 'Alerta ' + (k + 1) : 'Resumen'}"></button>`).join('')}</div><button type="button" class="ib" data-mov="1" aria-label="Siguiente carta">${ic('dcha', 16, 2.4)}</button></div></div>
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

/* ---------- Alertas: tarjetas de cristal; se busca y filtra desde el asistente */
function vAlertas(m) {
  m.innerHTML = `<header class="cab-vista"><div><h1 class="titulo">Alertas</h1><p class="sub" id="al-n"></p></div>
      <div class="acc"><button type="button" class="btn" id="b-filt2">${ic('filtro', 16)} Filtros</button><button type="button" class="btn" id="b-buscar">${ic('lupa', 16)} Buscar</button></div></header>
    <div class="activos" id="activos"></div><div class="mosaico" id="mos"></div>`;
  $('#b-filt2', m).onclick = ev => { ev.stopPropagation(); verFiltros(!K.verFiltros); };
  $('#b-buscar', m).onclick = () => { const b = $('.bot-btn'); if (b && b.getAttribute('aria-expanded') !== 'true') b.click(); };
  pintarMosaico(true);
}
function pintarMosaico(animar) {
  const host = $('#mos'); if (!host) return; const L = listaAlertas(), ab = L.filter(x => x.a.estado === 'abierta'), ce = L.filter(x => x.a.estado !== 'abierta'), act = filtrosActivos();
  $('#al-n').textContent = `${L.length} alertas${act.length ? ' con tus filtros' : ''}. Pulsa una para abrirla; la prioridad es el número del anillo.`;
  $('#activos').innerHTML = act.map(k => `<span class="f-activo">${esc(NOMBRE_F[k](E.filtro[k]))}<button type="button" data-quita="${k}" aria-label="Quitar">${ic('cerrar', 11, 3)}</button></span>`).join('') + (act.length ? `<button type="button" class="chip-b" data-quita="*">Limpiar</button>` : '');
  conectarQuitar($('#activos'), () => { sincronizarFiltros(); pintarOrnamento(); pintarMosaico(true); });
  const t = ({ a, sc }, i) => `<button type="button" class="tarj${animar ? ' entra' : ''}${a.estado === 'abierta' ? ' abierta' : ''}" data-id="${a.alerta_id}" style="animation-delay:${Math.min(i, 12) * 35}ms">
      <span class="fila">${anillo(sc, 54, 5)}<span class="t">${esc(a.titulo)}</span></span>
      <span class="meta">${a.estado === 'abierta' ? `<span class="chip ab">Abierta · ${a.dias} d</span>` : `<span>${fecha(a.t0)} – ${fecha(a.t1)}</span>`}<span>${tipoTxt(a.tipo_alerta)}</span>${E.hechas.has(a.alerta_id) ? `<span class="chip ok">${ic('ok', 10, 3)} Plan en marcha</span>` : ''}</span>
      <span class="pie"><span class="imp num" style="color:${colImp(a.impacto_eur)}">${eurK(a.impacto_eur)}</span>${spark(a, 160, 40)}</span></button>`;
  host.classList.toggle('quieto', !animar);
  host.innerHTML = L.length ? (ab.length ? `<h2 class="grupo-e">Abiertas · ${ab.length}</h2>${ab.map(t).join('')}` : '') + (ce.length ? `<h2 class="grupo-e">Cerradas · ${ce.length}</h2>${ce.map((x, i) => t(x, i + ab.length)).join('')}` : '')
    : '<div class="ventana vacio"><b>Ninguna alerta con esos filtros.</b><br>Prueba a quitar alguno o escribe otra cosa.</div>';
  $$('.tarj', host).forEach(b => {
    b.onclick = () => abrirAlerta(b.dataset.id, b);
    b.onpointermove = ev => { const r = b.getBoundingClientRect(); b.style.setProperty('--mx', ev.clientX - r.left + 'px'); b.style.setProperty('--my', ev.clientY - r.top + 'px'); };
    b.addEventListener('animationend', () => b.classList.remove('entra'), { once: true });
  });
}

/* ---------- La red: mapa grande con rebobinar flotante; marcas en círculo */
function vRed(m) {
  m.innerHTML = `<header class="cab-vista"><div><h1 class="titulo">La red</h1><p class="sub">De lo general a lo concreto: país → región → local. Nada se pierde; solo se pliega.</p></div></header>
    <div class="fila-red">
      <section class="ventana v-mapa grande" aria-label="Mapa de la red"><div class="mapa-lienzo" id="mapa-r"></div>
        <div class="ley-flota arriba"><span class="esc"><small>cae</small><i style="background:${LEYENDA_ESC}"></i><small>sube</small></span><span><i class="pul"></i>alerta abierta</span></div>
        <div class="rebob-o"><button type="button" class="play" id="rb-play" aria-label="Rebobinar día a día">${ic('play', 17)}</button>
          <button type="button" class="vel num" id="rb-vel" aria-label="Velocidad: cambia entre ×1, ×2 y ×4" title="Velocidad">${VELOCIDADES[K.vel][0]}</button>
          <button type="button" class="paso" id="rb-ant" aria-label="Día anterior (con Mayús, semana anterior)" title="Día anterior · Mayús: semana">${ic('izq', 16, 2.4)}</button>
          <label class="oculto" for="rb">Día que se muestra</label><input type="range" id="rb" min="${D.semA[0]}" max="${D.hoy}" value="${K.dia}">
          <button type="button" class="paso" id="rb-sig" aria-label="Día siguiente (con Mayús, semana siguiente)" title="Día siguiente · Mayús: semana">${ic('dcha', 16, 2.4)}</button>
          <span class="rb-fecha"><button type="button" class="fecha num" id="rb-f" aria-label="Elegir una fecha" title="Elegir una fecha" aria-haspopup="dialog" aria-expanded="false"></button><div class="cal" id="rb-cal" role="dialog" aria-label="Elegir una fecha" hidden></div></span>
          <button type="button" class="hoy" id="rb-hoy">Hoy</button></div><span class="asa" aria-hidden="true"></span></section>
      <div class="pila">
        <section class="ventana"><h2 class="h2">Por marca</h2><p class="sub">Ventas de las últimas 4 semanas frente a lo habitual</p><div class="marcas">${porMarca().map(x => gauge({ n: pct(x.v), fmt: 'texto', sinContar: true, cls: x.v < 0 ? 'baja-tx' : 'sube-tx', txt: x.n, sub: `${x.locales} locales · ${x.ab ? x.ab + (x.ab === 1 ? ' abierta' : ' abiertas') : 'sin alertas'}`, f: 1, col: 'url(#gEsc)', marca: (x.v + 5) / 10, ext: ['−5', '+5'], peq: true })).join('')}</div></section>
        <section class="ventana"><h2 class="h2" id="rb-tit">Abiertas</h2><p class="sub" id="rb-s"></p><div class="lis" id="rb-lista"></div></section>
      </div>
    </div>
    <section class="ventana"><div class="cab-v"><h2 class="h2">Semana a semana, por niveles</h2><span class="sub">pulsa un país o una región para desplegarla</span></div><div id="mz" style="overflow-x:auto"></div></section>`;
  MAPA = mapaRed($('#mapa-r', m), { alLocal: consulta });
  matrizNiveles($('#mz', m), { alLocal: consulta });
  let ultima = '';
  REB = rebobinador({
    mapa: () => MAPA, alPlay: () => { $('#rb-play').innerHTML = ic('pausa', 17); $('#rb-play').setAttribute('aria-label', 'Pausa'); },
    alParar: () => { const b = $('#rb-play'); if (b) { b.innerHTML = ic('play', 17); b.setAttribute('aria-label', 'Rebobinar día a día'); } },
    alFijar: x => {
      if (!$('#rb')) return; $('#rb').value = x.dia; $('#rb').style.setProperty('--p', ((x.dia - D.semA[0]) / (D.hoy - D.semA[0]) * 100).toFixed(1) + '%');
      $('#rb-f').textContent = x.fecha; $('#rb-hoy').hidden = x.hoy;
      $('#rb-tit').textContent = x.hoy ? 'Abiertas hoy' : 'Abiertas ese día'; $('#rb-s').textContent = x.abiertas.length ? `${x.abiertas.length} alertas · la red ${pct(x.red)} esa semana` : 'Ninguna alerta abierta';
      /* la lista solo se repinta si cambia, para que no parpadee al reproducir */
      const firma = x.abiertas.slice(0, 6).map(y => y.id).join(); if (firma === ultima) return; ultima = firma;
      $('#rb-lista').innerHTML = x.abiertas.slice(0, 6).map(y => `<button type="button" class="r" data-r="${y.rid}"><span class="anillo-mini" style="--v:${y.sc}">${y.sc}</span><span><b>${esc(nombreR(y.rid))}</b><small>${esc(y.canal)} · ${tipoTxt(y.tipo)}</small></span><span class="v num" style="color:${colImp(y.imp)}">${eurK(y.imp)}</span></button>`).join('') || '<p class="sub">Nada abierto ese día.</p>';
      $$('#rb-lista .r').forEach(el => el.onclick = () => { const a = ABIERTAS.find(a => a.restaurante_id === el.dataset.r); a ? abrirAlerta(a.alerta_id, el) : preguntar('¿Cómo va ' + nombreR(el.dataset.r) + '?'); });
    }
  });
  $('#rb', m).oninput = ev => { REB.parar(); REB.fijar(+ev.target.value); };
  $('#rb-play', m).onclick = () => REB.play();
  $('#rb-vel', m).onclick = ev => { ev.currentTarget.textContent = REB.velocidad(); };
  $('#rb-ant', m).onclick = ev => REB.mover(ev.shiftKey ? -7 : -1);
  $('#rb-sig', m).onclick = ev => REB.mover(ev.shiftKey ? 7 : 1);
  $('#rb-f', m).onclick = ev => { ev.stopPropagation(); calendario($('#rb-cal', m), $('#rb-f', m), { dia: K.dia, min: D.semA[0], max: D.hoy, alElegir: d => REB.mover(d - K.dia) }); };
  $('#rb', m).onkeydown = ev => { if (ev.shiftKey && (ev.key === 'ArrowLeft' || ev.key === 'ArrowRight')) { ev.preventDefault(); REB.mover(ev.key === 'ArrowLeft' ? -7 : 7); } };
  $('#rb-hoy', m).onclick = () => { REB.parar(); REB.fijar(D.hoy); };
  REB.fijar(K.dia);
  animarGauges(m);
}

/* ---------- Tareas */
let MOVIDA = null;   /* la tarea que acaba de cambiar de columna: es la única que se anima al repintar */
function vTareas(m) {
  const { n, h } = progresoTareas(), quieto = !m.classList.contains('vista-entra');
  m.innerHTML = `<header class="cab-vista"><div><h1 class="titulo">Tareas</h1><p class="sub">Lo que sale de los planes aceptados. Pulsa para avanzar cada tarea.</p></div>
      <div class="prog-c ventana">${anillosTareas(120)}<div>${leyTareas()}<p class="sub">${n ? (h === n ? '¡Todo hecho!' : `${n - h} por hacer`) : 'Sin tareas todavía'}</p></div></div></header>
    <div class="kanban${quieto ? ' quieto' : ''}">${ESTADOS_T.map(([k, nombre]) => `<section class="ventana col" data-col="${k}"><h3>${nombre}<span class="bola">${tareasDe(k).length}</span></h3>
      ${tareasDe(k).map((t, i) => `<div class="tk${t.id === MOVIDA ? ' llega' : ''}" data-t="${t.id}" style="animation-delay:${i * 40}ms"><b>${esc(t.txt)}</b><small>${esc(POR_ID.get(t.alerta)?.restaurante || '')} · ${esc(t.quien)}</small>
        <div class="acc">${k !== 'hecho' ? `<button type="button" class="chip-b" data-mover="${k === 'pend' ? 'curso' : 'hecho'}">${k === 'pend' ? 'Empezar' : ic('ok', 13, 3) + ' Hecha'}</button>` : `<span class="chip ok">${ic('ok', 12, 3)} Hecha</span>`}<button type="button" class="chip-b" data-id="${t.alerta}">Ver alerta</button></div></div>`).join('') || `<p class="vacio">${k === 'pend' ? 'Acepta el plan de una alerta y sus pasos llegarán aquí.' : 'Nada por aquí.'}</p>`}</section>`).join('')}</div>`;
  MOVIDA = null; animarAnillos(m);
  $$('[data-mover]', m).forEach(b => b.onclick = () => { const el = b.closest('.tk'); el.classList.add('sale'); MOVIDA = el.dataset.t; setTimeout(() => avanzarTarea(el.dataset.t, b.dataset.mover), MOV ? 360 : 0); });
  $$('.tk [data-id]', m).forEach(b => b.onclick = () => abrirAlerta(b.dataset.id, b.closest('.tk')));
}

/* ---------- Ajustes y ayuda */
function vAjustes(m) {
  m.innerHTML = `<header class="cab-vista"><div><h1 class="titulo">Ajustes y ayuda</h1><p class="sub">Preferencias de la demo y una guía rápida para leer Vigía.</p></div></header>
    <div class="aj"><section class="ventana"><h2 class="h2">Preferencias</h2>${prefsHTML((t, s, c) => `<div class="interr"><span><b>${t}</b><small>${s}</small></span>${c}</div>`)}</section>
    <section class="ventana ayuda"><h2 class="h2">Guía rápida</h2>${GUIA.map(([t, p], i) => `<details ${i ? '' : 'open'}><summary>${t}</summary><p>${p}</p></details>`).join('')}</section></div>`;
  conectarPrefs(m, () => rehacer(vAjustes));
}


/* ---------- detalle de la alerta: índice lateral numerado y cada apartado en su tarjeta, con número y para qué sirve */
const DESC_SEC = { resumen: 'Qué pasa, en una frase y cuatro cifras', grafico: 'Las ventas frente a lo habitual', plan: 'El plan de la IA, en tres pasos', ruido: 'Las pruebas de que es real', prioridad: 'De dónde sale su número', impacto: 'Lo perdido y lo que cuesta esperar', impactoPos: 'Lo vendido de más y cuánto suma si dura', pregunta: 'Pregunta a la IA sobre este caso', fuentes: 'Cómo se calcula cada cifra' };
const descSec = k => (k === 'impacto' && E.sel && (POR_ID.get(E.sel) || {}).impacto_eur > 0 ? DESC_SEC.impactoPos : DESC_SEC[k]) || '';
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

/* ---------- logo: el catalejo en 3D (prototipos/logo/catalejo-clasico.html)
   Tramos cilíndricos y cónicos vistos en perspectiva, así que gira de verdad sin aplastarse. Se pinta en función
   del tiempo: LOGO.pintar(svg, t). En reposo (t = 0) es el logo fijo del riel y del favicon; al abrir la app corre
   una vez: gira hacia nosotros, nos acercamos al ocular y su aro se convierte en el visor con la línea de ventas. */
const LOGO = (() => {
  const W = 40, C = 20, D = 45, S = 1.95, L = 14.6, R_VISOR = 11.5, N = 56, BL = '#fff', TR = 1.5, FIN = 7.2;
  const TRAMOS = [
    { k: 'ocular', x0: 0, x1: 2.3, r0: .95, r1: .95 },
    { k: 'tubo1', x0: 2.3, x1: 7.4, r0: 1.45, r1: 1.45, juntas: [4.9] },
    { k: 'anillo', x0: 7.4, x1: 8.3, r0: 1.95, r1: 1.95, macizo: true },
    { k: 'tubo2', x0: 8.3, x1: L, r0: 2.1, r1: 2.85, juntas: [11.3], lente: true }];
  const sum = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]], res = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
  const mul = (a, k) => [a[0] * k, a[1] * k, a[2] * k], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const cruz = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const norm = a => mul(a, 1 / Math.hypot(...a));
  const lerp = (a, b, t) => a + (b - a) * t, lerpV = (a, b, t) => a.map((v, i) => lerp(v, b[i], t));
  const slerp = (a, b, t) => { const om = Math.acos(Math.min(1, Math.max(-1, dot(a, b)))); if (om < 1e-4) return lerpV(a, b, t); const s = Math.sin(om); return sum(mul(a, Math.sin((1 - t) * om) / s), mul(b, Math.sin(t * om) / s)); };
  const tramo = (t, a, b) => Math.min(1, Math.max(0, (t - a) / (b - a)));
  const suave = x => x * x * (3 - 2 * x), io3 = x => x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2, sale = x => 1 - Math.pow(1 - x, 3);
  const CAM = [0, 0, D], proy = p => { const k = D / (D - p[2]); return [C + S * p[0] * k, C + S * p[1] * k]; };
  const base = d => { const u = norm(cruz(d, Math.abs(d[2]) > .9 ? [0, 1, 0] : [0, 0, 1])); return [u, cruz(d, u)]; };
  const circulo = (c, r, u, v) => Array.from({ length: N }, (_, i) => { const a = i / N * 2 * Math.PI; return sum(c, sum(mul(u, r * Math.cos(a)), mul(v, r * Math.sin(a)))); });
  function envolvente(pts) {
    pts = pts.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    const x = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]), inf = [], sup = [];
    for (const p of pts) { while (inf.length > 1 && x(inf[inf.length - 2], inf[inf.length - 1], p) <= 0) inf.pop(); inf.push(p); }
    for (const p of pts.slice().reverse()) { while (sup.length > 1 && x(sup[sup.length - 2], sup[sup.length - 1], p) <= 0) sup.pop(); sup.push(p); }
    return inf.slice(0, -1).concat(sup.slice(0, -1));
  }
  const ruta = (pts, cerrar = true) => pts.length ? 'M' + pts.map(p => p[0].toFixed(2) + ' ' + p[1].toFixed(2)).join('L') + (cerrar ? 'Z' : '') : '';
  const mira = (p, n) => dot(n, res(CAM, p)) > 0;
  const rd = g => g * Math.PI / 180;
  const D0 = norm([Math.cos(rd(-34)) * .93, Math.sin(rd(-34)) * .93, .37]), D1 = [0, 0, -1];
  const CENTRO0 = [-.35, .55, 0], CENTRO1 = [0, 0, -L / 2], Z_FINAL = D - D * .95 * S / R_VISOR, Z_GIRO = 26;
  const SERIE = 'M5.6 14.6l2.4-1 2 .9 2-5.6 2 4.2 2-1.1 2.4.9';
  const estrella = (x, y, r) => `<path fill="${BL}" d="M${x} ${y - r}l${r * .32} ${r * .68} ${r * .68} ${r * .32}-${r * .68} ${r * .32}-${r * .32} ${r * .68}-${r * .32}-${r * .68}-${r * .68}-${r * .32} ${r * .68}-${r * .32}z"/>`;
  let n = 0;
  function nuevo(radio = 0) {
    const uid = 'lg' + (n++), s = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    s.setAttribute('viewBox', `0 0 ${W} ${W}`); s.setAttribute('aria-hidden', 'true'); s.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
    s.dataset.uid = uid;
    s.innerHTML = `<defs><linearGradient id="f${uid}" gradientUnits="userSpaceOnUse" x1="2" y1="6" x2="38" y2="34"><stop offset="0" stop-color="#F2A81D"/><stop offset=".38" stop-color="#EE7A2A"/><stop offset=".72" stop-color="#E2561B"/><stop offset="1" stop-color="#C62E1F"/></linearGradient>
      <radialGradient id="cr${uid}" cx=".35" cy=".35" r=".8"><stop offset="0" stop-color="#fff" stop-opacity=".55"/><stop offset=".6" stop-color="#FFD9A8" stop-opacity=".35"/><stop offset="1" stop-color="#C9461A" stop-opacity=".55"/></radialGradient>
      <clipPath id="v${uid}" class="lg-recorte"></clipPath></defs><rect width="${W}" height="${W}" rx="${radio}" fill="url(#f${uid})"/><g class="lg-cuadro"></g>`;
    return s;
  }
  function pintar(svg, t) {
    const uid = svg.dataset.uid, fondo = `url(#f${uid})`;
    const g = io3(tramo(t, .8, 3.3)), a = io3(tramo(t, 3.2, 4.8));
    const d = norm(slerp(D0, D1, g)), E = sum(sum(lerpV(CENTRO0, CENTRO1, g), mul(d, -L / 2)), [0, 0, Z_GIRO * g + (Z_FINAL - Z_GIRO) * a]);
    const [u, v] = base(d), otros = 1 - suave(tramo(t, 3.9, 4.6));
    const piezas = TRAMOS.map(s => { const c0 = sum(E, mul(d, s.x0)), c1 = sum(E, mul(d, s.x1)); return { s, c0, c1, k0: circulo(c0, s.r0, u, v), k1: circulo(c1, s.r1, u, v), z: (c0[2] + c1[2]) / 2 }; }).sort((p, q) => p.z - q.z);
    const capas = []; let ojo = null;
    for (const { s, c0, c1, k0, k1 } of piezas) {
      const esOcular = s.k === 'ocular';
      let h = `<path d="${ruta(envolvente(k0.concat(k1).map(proy)))}" fill="${s.macizo ? BL : fondo}" stroke="${BL}" stroke-width="${TR}" stroke-linejoin="round"/>`;
      (s.juntas || []).forEach(x => {
        const c = sum(E, mul(d, x)), r = lerp(s.r0, s.r1, (x - s.x0) / (s.x1 - s.x0)), arcos = []; let arco = [];
        for (let i = 0; i <= N; i++) { const an = i / N * 2 * Math.PI, w = sum(mul(u, Math.cos(an)), mul(v, Math.sin(an))), q = sum(c, mul(w, r)); if (dot(w, res(CAM, q)) > 0) arco.push(proy(q)); else if (arco.length) { arcos.push(arco); arco = []; } }
        if (arco.length) arcos.push(arco);
        arcos.forEach(ar => h += `<path d="${ruta(ar, false)}" fill="none" stroke="${BL}" stroke-width="${TR * .7}" stroke-linecap="round" opacity=".6"/>`);
      });
      if (!esOcular && mira(c1, d)) {
        h += `<path d="${ruta(k1.map(proy))}" fill="${s.lente ? `url(#cr${uid})` : fondo}" stroke="${BL}" stroke-width="${TR}"/>`;
        if (s.lente) { const q = proy(sum(c1, sum(mul(u, -.42 * s.r1), mul(v, -.42 * s.r1)))); h += `<circle cx="${q[0].toFixed(2)}" cy="${q[1].toFixed(2)}" r=".55" fill="${BL}" opacity=".9"/>`; }
      }
      if (!esOcular && mira(c0, mul(d, -1))) h += `<path d="${ruta(k0.map(proy))}" fill="${fondo}" stroke="${BL}" stroke-width="${TR}"/>`;
      if (esOcular && mira(c0, mul(d, -1))) ojo = { pts: k0.map(proy), c: proy(c0) };
      capas.push(`<g opacity="${(esOcular ? 1 : otros).toFixed(3)}">${h}</g>`);
    }
    let visor = '';
    if (ojo) {
      capas.push(`<path d="${ruta(ojo.pts)}" fill="${fondo}" stroke="${BL}" stroke-width="${lerp(TR, 2.2 * R_VISOR / 8.8, suave(tramo(t, 3.6, 4.8))).toFixed(2)}"/>`);
      const vis = suave(tramo(t, 4.35, 4.8));
      if (vis > 0) {
        const k = Math.max(...ojo.pts.map(q => Math.hypot(q[0] - ojo.c[0], q[1] - ojo.c[1]))) / 8.8, linea = 1 - suave(tramo(t, 4.8, 5.9));
        const ePico = t < 5.85 ? 0 : t < 6.05 ? lerp(.3, 1.5, sale(tramo(t, 5.85, 6.05))) : lerp(1.5, 1, suave(tramo(t, 6.05, 6.35)));
        const aro = tramo(t, 6.05, 7), oAro = t < 6.05 ? 0 : aro < .15 ? aro / .15 * .9 : .9 * (1 - (aro - .15) / .85);
        svg.querySelector('.lg-recorte').innerHTML = `<path d="${ruta(ojo.pts)}"/>`;
        visor = `<g clip-path="url(#v${uid})" opacity="${vis.toFixed(3)}"><g transform="translate(${ojo.c[0].toFixed(2)} ${ojo.c[1].toFixed(2)}) scale(${k.toFixed(4)}) translate(-12 -12)" fill="none" stroke="${BL}" stroke-linecap="round" stroke-linejoin="round">
          <circle cx="12" cy="12" r="7.2" stroke-width=".9" opacity=".35"/><path stroke-width="1.4" d="M12 3.2v1.7M12 19.1v1.7M3.2 12h1.7M19.1 12h1.7"/>
          <path d="${SERIE}" pathLength="1" stroke-dasharray="1" stroke-dashoffset="${linea.toFixed(3)}" stroke-width="1.7"/>
          ${ePico ? `<circle cx="12" cy="8.9" r="${(1.15 * ePico).toFixed(3)}" fill="${BL}" stroke="none"/>` : ''}
          ${oAro > 0 ? `<circle cx="12" cy="8.9" r="${(2 * lerp(.5, 1.9, sale(aro))).toFixed(3)}" stroke-width="1.1" opacity="${oAro.toFixed(3)}"/>` : ''}</g></g>`;
      }
    }
    const est = 1 - suave(tramo(t, .8, 1.3));
    svg.querySelector('.lg-cuadro').innerHTML = capas.join('') + visor + (est > 0 ? `<g opacity="${est.toFixed(3)}">${estrella(33.4, 6.6, 2.6)}</g>` : '');
    return svg;
  }
  /* el logo fijo: se calcula una vez y se reutiliza */
  let fijoHTML = null;
  const fijo = () => { if (!fijoHTML) fijoHTML = pintar(nuevo(), 0).innerHTML; const s = nuevo(); s.innerHTML = fijoHTML.replaceAll(/lg\d+/g, s.dataset.uid); return s; };
  /* favicon: el mismo logo, con las esquinas redondeadas */
  function favicon() {
    const s = pintar(nuevo(12), 0), l = document.createElement('link');
    l.rel = 'icon'; l.type = 'image/svg+xml'; l.href = 'data:image/svg+xml,' + encodeURIComponent(new XMLSerializer().serializeToString(s));
    document.head.appendChild(l);
  }
  return { nuevo, pintar, fijo, favicon, FIN };
})();

/* ---------- fondo «Retrofuturo»: la línea temporal en tres cintas que cruzan la pantalla en una S, con luces que
   las recorren. Una hebra roja se separa de la cinta central, cae y vuelve a unirse (una anomalía que se recupera).
   Alrededor, formas de cartel de los 70: un cuarto de círculo a franjas, un medio sol que asoma y estrellas.
   Se pinta una vez; solo se animan transform, opacity y el avance de las luces por su trazado. */
function fondoRetro() {
  const bez = (p, t) => { const u = 1 - t; return [0, 1].map(k => u * u * u * p[0][k] + 3 * u * u * t * p[1][k] + 3 * u * t * t * p[2][k] + t * t * t * p[3][k]); };
  const P = [[-80, 760], [330, 760], [520, 360], [900, 360]], Q = [[900, 360], [1220, 360], [1300, 560], [1540, 470]];
  const f = t => t < .5 ? bez(P, t * 2) : bez(Q, t * 2 - 1);   /* dos tramos con la misma tangente en la cresta: sin quiebro */
  const nor = t => { const a = f(Math.max(0, t - 1e-3)), b = f(Math.min(1, t + 1e-3)), dx = b[0] - a[0], dy = b[1] - a[1], n = Math.hypot(dx, dy) || 1; return [-dy / n, dx / n]; };
  const linea = (off, n, t0 = 0, t1 = 1) => { let d = ''; for (let i = 0; i <= n; i++) { const t = t0 + (t1 - t0) * i / n, [x, y] = f(t), [nx, ny] = nor(t), o = off(t); d += (i ? 'L' : 'M') + (x + nx * o).toFixed(1) + ' ' + (y + ny * o).toFixed(1); } return d; };
  const SEP = 32, cintas = [0, 1, 2].map(i => linea(() => (i - 1) * SEP, 160));
  const tramo = linea(t => 130 * Math.exp(-(((t - .74) / .07) ** 2)), 90, .6, .88);
  const est = 'M0 -9L2.3 -2.3 9 0 2.3 2.3 0 9-2.3 2.3-9 0-2.3-2.3Z';
  return `<div class="retro-fondo"><svg viewBox="0 0 1440 900" preserveAspectRatio="xMidYMid slice">
    ${[[40, 3], [62, 2], [84, 1]].map(([r, b]) => `<circle cx="0" cy="0" r="${r}" fill="none" stroke="var(--banda${b})" stroke-width="13"/>`).join('')}
    <circle class="rf-orbita" r="3.5" style="offset-path:path('M62 0 A62 62 0 0 1 0 62')"/>
    <g class="rf-medio"><circle cx="1320" cy="905" r="250" fill="none" stroke="var(--ln2)" stroke-width="2"/>${[[200, 1], [150, 2], [100, 3]].map(([r, b]) => `<circle cx="1320" cy="905" r="${r}" fill="var(--banda${b})"/>`).join('')}</g>
    ${[[1180, 150], [1290, 230], [620, 610], [300, 250], [960, 690]].map(([x, y], k) => `<path class="rf-est" style="animation-delay:${-k * 1.3}s" transform="translate(${x} ${y})" fill="var(--banda3)" d="${est}"/>`).join('')}
    <path class="rf-rama" d="${tramo}" fill="none" stroke="var(--rama)" stroke-width="9" stroke-linecap="round" pathLength="1"/>
    ${cintas.map((d, i) => `<path d="${d}" fill="none" stroke="var(--banda${i + 1})" stroke-width="26" stroke-linecap="round"/>`).join('')}
    ${cintas.map((d, i) => [0, 1].map(j => `<circle class="rf-luz" r="${6 - i}" style="offset-path:path('${d}');animation-delay:${(-i * 3.1 - j * 4.6).toFixed(1)}s"/>`).join('')).join('')}
    <circle class="rf-roja" r="7" style="offset-path:path('${tramo}')"/></svg></div>`;
}

/* ---------- arranque animado: la primera vez en cada sesión, el logo corre una vez antes de la portada.
   Se salta con un clic, con «Saltar» o con Esc; con «reducir movimiento» no aparece. */
function arranque() {
  let visto = false; try { visto = sessionStorage.getItem('vigia-arranque') === '1'; sessionStorage.setItem('vigia-arranque', '1'); } catch (e) { }
  if (visto || !MOV) return;
  const capa = document.createElement('div'); capa.className = 'arranque'; capa.setAttribute('data-sin-traducir', '');
  capa.innerHTML = fondoRetro() + `<div class="arr-marca"><span class="arr-logo"></span><b>Vigía</b></div><span class="arr-lema">${esc(tr('Radar de ventas'))}</span><button type="button" class="btn arr-saltar">${esc(tr('Saltar'))}</button>`;
  document.body.appendChild(capa); document.body.classList.add('con-arranque');   /* debajo no se pinta ni se anima nada */
  const svg = LOGO.nuevo(); $('.arr-logo', capa).appendChild(svg); LOGO.pintar(svg, 0);
  let t0 = null, vivo = true;
  const cerrar = () => {
    if (!vivo) return; vivo = false; removeEventListener('keydown', tecla);
    capa.classList.add('sale'); setTimeout(() => capa.remove(), 600);
    document.body.classList.remove('con-arranque'); moverInd();
    const m = $('#vista'); m.classList.remove('vista-entra'); void m.offsetWidth; m.classList.add('vista-entra');   /* la portada entra al irse el logo */
  };
  const tecla = ev => { if (ev.key === 'Escape') cerrar(); };
  addEventListener('keydown', tecla);
  capa.onclick = cerrar;
  const paso = now => { if (!vivo) return; t0 = t0 ?? now; const t = Math.min(LOGO.FIN, (now - t0) / 1000); LOGO.pintar(svg, t); if (t < LOGO.FIN) requestAnimationFrame(paso); else setTimeout(cerrar, 500); };
  requestAnimationFrame(paso);
}

/* ---------- arranque */
const RUTAS = { inicio: () => vista(vInicio), alertas: () => vista(vAlertas), red: () => vista(vRed), tareas: () => vista(vTareas), ajustes: () => vista(vAjustes) };
function vista(fn) { const m = $('#vista'); m.classList.remove('vista-entra'); void m.offsetWidth; m.classList.add('vista-entra'); fn(m); }
PANEL.sinMorph = true;
montarApp({
  rutas: RUTAS,
  antes: () => {
    document.body.insertAdjacentHTML('afterbegin', `<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
      <linearGradient id="gEsc" x1="0" y1="0" x2="1" y2="0"><stop offset="0" style="stop-color:var(--baja)"/><stop offset=".5" style="stop-color:var(--neutro)"/><stop offset="1" style="stop-color:var(--sube)"/></linearGradient>
      <linearGradient id="gBajaH" x1="0" y1="1" x2="1" y2="0"><stop offset="0" style="stop-color:var(--g-baja2)"/><stop offset="1" style="stop-color:var(--g-baja1)"/></linearGradient>
      <linearGradient id="gOk" x1="0" y1="1" x2="1" y2="0"><stop offset="0" style="stop-color:var(--g-sube2)"/><stop offset="1" style="stop-color:var(--g-sube1)"/></linearGradient></defs></svg>`);
    $('.entorno').innerHTML = fondoRetro(); montarRiel(); pintarOrnamento(); pintarFiltros(); LOGO.favicon(); arranque();
    /* paralaje: la variable vive en el propio fondo (no en la raíz, que recalcularía toda la página) y se aplica una vez por fotograma */
    if (MOV) { const en = $('.entorno'); let x = 0, y = 0, pend = false; addEventListener('pointermove', ev => { x = ev.clientX / innerWidth - .5; y = ev.clientY / innerHeight - .5; if (pend) return; pend = true; requestAnimationFrame(() => { en.style.setProperty('--px', x.toFixed(3)); en.style.setProperty('--py', y.toFixed(3)); pend = false; }); }, { passive: true }); }
    document.addEventListener('click', ev => { if (K.verFiltros && !ev.target.closest('.ornamento')) verFiltros(false); });
    addEventListener('keydown', ev => { if (ev.key === 'Escape' && K.verFiltros) verFiltros(false); });
    let tr; addEventListener('resize', () => { moverInd(); clearTimeout(tr); tr = setTimeout(() => { const s = $('#sem'); if (s) { s.classList.add('quieto'); semanasBarras(s, 240, { izq: 34, rx: 3 }); } }, 150); });
    document.fonts && document.fonts.ready.then(moverInd);
  },
  alRuta: () => actualizarRiel(),
  alCambiar: k => {
    actualizarRiel(); if (k === 'tema') return;
    if (K.vista === 'inicio') { pintarGuia(); pintarTareasMini(); }
    if (K.vista === 'alertas') pintarMosaico(false);
    if (K.vista === 'tareas') rehacer(vTareas);
  },
  alPesos: () => { if (K.vista === 'alertas') pintarMosaico(false); }
});
