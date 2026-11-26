/* Datos derivados del día, servidor (vigia servir) y cifras de cabecera. */
/* ---------------------------------------------------------------- nombres: los códigos de los datos, en lenguaje de negocio */
const SIN_UBI = 'Sin ubicación';
const LUGARES = {
  alava: 'Álava', almeria: 'Almería', andalucia: 'Andalucía', aragon: 'Aragón', avila: 'Ávila', caceres: 'Cáceres', cadiz: 'Cádiz', castellon: 'Castellón',
  'castilla-la-mancha': 'Castilla-La Mancha', cataluna: 'Cataluña', cordoba: 'Córdoba', guipuzcoa: 'Guipúzcoa', jaen: 'Jaén', 'la-coruna': 'La Coruña',
  leon: 'León', 'castilla-y-leon': 'Castilla y León', malaga: 'Málaga', 'pais-vasco': 'País Vasco', 'region-de-murcia': 'Región de Murcia'
};
/* «castilla-y-leon» → «Castilla y León». Lo que ya viene escrito se deja igual; sin dato, «Sin ubicación» */
function lugarTxt(s) {
  if (!s || /^(-|n\/?d|nan|none|sin (provincia|ubicaci[oó]n))$/i.test(s)) return SIN_UBI;
  if (!/^[a-z]+(-[a-z]+)*$/.test(s)) return s;
  return LUGARES[s] || s.split('-').map((p, i) => i && /^(de|del|y)$/.test(p) ? p : p[0].toUpperCase() + p.slice(1)).join(' ');
}
const CANALES = { sala: 'Sala', domicilio: 'Domicilio', autoking: 'Autoking', delivery: 'Domicilio', drive: 'Autoking' };
const canalTxt = c => CANALES[sinTilde(c)] || c;
const TIPOLOGIA = { fs: 'Edificio propio', il: 'Calle o centro comercial', dr: 'Drive', fc: 'Food court' };
const TAMANO = { p: 'Pequeño', n: 'Normal', g: 'Grande' };
const UBICACION = { ordinal: 'Estándar', mall: 'Centro comercial', 'city-center': 'Centro ciudad', touristic: 'Zona turística' };
const marcaTxt = m => m === 'BK' ? 'Burger King' : m;
const conocido = (v, mapa) => v && !/^(-|n\/?d|nan)$/i.test(v) ? mapa[v] || v : null;
D.rest.forEach(r => { r.prov = lugarTxt(r.prov); r.com = lugarTxt(r.zona); r.tipTxt = conocido(r.tip, TIPOLOGIA); r.tamTxt = conocido(r.tam, TAMANO); r.ubiTxt = conocido(r.ubi, UBICACION); });
D.top.forEach(a => { a.canal = canalTxt(a.canal); a.provincia = lugarTxt(a.provincia); a.zona = lugarTxt(a.zona); });
D.todas.forEach(x => { x[10] = canalTxt(x[10]); });

/* ---------------------------------------------------------------- datos derivados */
const TOP = D.top.filter(a => D.win[a.alerta_id]);
const POR_ID = new Map(TOP.map(a => [a.alerta_id, a]));
const REST = new Map(D.rest.map(r => [r.id, r]));
const ABIERTAS = TOP.filter(a => a.estado === 'abierta').sort((a, b) => b.score - a.score);
const nombreR = rid => rid === '*' ? 'Toda la red' : (REST.get(rid) || {}).n || rid;
/* «R001 · Burger King · Navarra»: los datos son anónimos, no hay nombres ni direcciones */
const etiquetaR = rid => { const r = REST.get(rid); return r ? [r.n.split(' · ')[0], marcaTxt(r.m), r.prov].join(' · ') : nombreR(rid); };
const red4 = D.sem.slice(-4).reduce((x, y) => x + y, 0) / 4;
const caidasAb = ABIERTAS.filter(a => a.impacto_eur < 0);
const sumCaidas = caidasAb.reduce((x, a) => x + a.impacto_eur, 0);
const ritmoCaidas = caidasAb.reduce((x, a) => x + (a.impacto_proyectado_4s_eur || 0), 0) / 4;
const n30 = D.todas.filter(x => x[4] >= D.hoy - 29).length;
const VB = D.mapa.vb, PX = r => [VB[0] + r.x / 100 * VB[2], VB[1] + r.y / 100 * VB[3]];

/* En un episodio largo, «lo habitual» es el nivel de antes de empezar */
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

function componentesPrioridad(a) {
  const { wi, ws, wp } = E.w, total = wi + ws + wp || 1;
  return [wi * a.comp_impacto, ws * a.comp_rareza, wp * a.comp_urgencia].map(v => 100 * v / total);
}

function repuntuar(lista) {
  const { wi, ws, wp } = E.w, tt = wi + ws + wp || 1, f = (a, x, y, z) => x * (a.comp_impacto || 0) + y * (a.severidad || 0) + z * (a.persistencia || 0);
  return lista.map(a => ({ a, sc: a._api?.prioridad_puntos ?? (a.comp_urgencia != null
    ? Math.round(componentesPrioridad(a).reduce((total, parte) => total + parte, 0) * 10) / 10
    : Math.min(100, Math.round(a.score * (f(a, wi, ws, wp) / tt) / (f(a, 50, 30, 20) / 100 || 1)))) }))
    .sort((x, y) => y.sc - x.sc || y.a.score - x.a.score);
}
const scoreDe = a => (repuntuar([a])[0] || {}).sc ?? Math.round(a.score);
const nivelTxt = sc => sc >= (D.prioridad_diaria?.alta ?? 60) ? 'alta' : sc >= (D.prioridad_diaria?.media ?? 35) ? 'media' : 'baja';
const nivelAlerta = (a, sc) => a._api?.prioridad ?? nivelTxt(sc);
/* En el contrato y en los episodios, cuando se señalan ambas métricas el porcentaje mostrado es el de ventas. */
const metricaDesviacion = a => a.metrica === 'tickets' ? 'Tickets' : 'Ventas';

/* Provincias y niveles comunidad → provincia → local. El mapa trabaja con esto. */
const media = xs => { const v = xs.filter(x => x != null); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null; };
const MAT = new Map(D.mat.map(x => [x.id, x]));
const REGIONES = (() => {
  const m = new Map();
  D.rest.forEach(r => { const k = r.com + '|' + r.prov; if (!m.has(k)) m.set(k, { id: k, com: r.com, n: r.prov, locales: [] }); m.get(k).locales.push(r); });
  return [...m.values()].map(g => {
    const pts = g.locales.filter(r => r.x != null).map(PX), ab = g.locales.reduce((s, r) => s + r.ab, 0);
    const mats = g.locales.map(r => MAT.get(r.id)).filter(Boolean);
    return { ...g, x: media(pts.map(p => p[0])), y: media(pts.map(p => p[1])), k: g.locales.length, ab, vol: g.locales.reduce((s, r) => s + r.vol, 0), m4: media(g.locales.map(r => r.m4)), v: D.sem.map((_, i) => media(mats.map(f => f.v[i]))) };
  }).sort((a, b) => (a.m4 ?? 0) - (b.m4 ?? 0));
})();
/* En el mapa solo lo que tiene posición; el resto sigue en la tabla y en las alertas */
const ALIAS_PROV = { 'a-coruna': 'la-coruna', 'santa-cruz-de-tenerife': 'tenerife', 'illes-balears': 'baleares', bizkaia: 'vizcaya', gipuzkoa: 'guipuzcoa' };
const claveProv = n => { const k = sinTilde(n).replace(/ /g, '-'); return ALIAS_PROV[k] || k; };
REGIONES.forEach(g => { g.geo = claveProv(g.n); });
const EN_MAPA = REGIONES.filter(g => PROV_MAPA.prov[g.geo]);
const COMUNIDADES = [...new Set(REGIONES.map(g => g.com))].map(n => {
  const rs = REGIONES.filter(g => g.com === n), locs = rs.flatMap(g => g.locales).map(r => MAT.get(r.id)).filter(Boolean);
  return { id: 'c|' + n, n, regiones: rs, k: rs.reduce((s, g) => s + g.k, 0), ab: rs.reduce((s, g) => s + g.ab, 0), m4: media(locs.map(f => f.m4)), v: D.sem.map((_, i) => media(locs.map(f => f.v[i]))) };
}).sort((a, b) => (a.n === SIN_UBI) - (b.n === SIN_UBI) || (a.m4 ?? 0) - (b.m4 ?? 0));

/* Color divergente que sigue al estilo activo (variables --baja, --sube y --neutro) */
function tono(v) {
  if (v == null) return 'var(--vacio, transparent)';
  const a = Math.abs(v); if (a < 2) return 'var(--neutro)';
  const p = a < 4 ? 25 : a < 7 ? 45 : a < 10 ? 65 : a < 15 ? 84 : 100;
  return `color-mix(in oklab, var(--${v < 0 ? 'baja' : 'sube'}) ${p}%, var(--neutro))`;
}
const ESCALA = [-16, -12, -8, -5, 0, 5, 8, 12, 16].map(tono);

/* ---------------------------------------------------------------- servidor (vigia servir)
   Abierta como fichero no hay servidor y todo se resuelve en el navegador. Servida con `vigia servir`:
   las valoraciones se guardan en outputs/feedback.csv y, si hay IA configurada, el asistente y la explicación
   de cada alerta los redacta la IA (/api/interfaz/copilot, /api/explicar) con las cifras comprobadas por el motor. */
const SRV = { on: false, ia: false };
SRV.listo = /^https?:$/.test(location.protocol)
  ? fetch('/api/interfaz/estado', { cache: 'no-store' }).then(r => r.ok ? r.json() : {}).then(j => { SRV.on = !!j.servidor; SRV.ia = !!j.ia; }).catch(() => { })
  : Promise.resolve();
async function api(ruta, datos) {
  const r = await fetch(ruta, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...datos, idioma: IDI }) });
  if (!r.ok) throw new Error('HTTP ' + r.status);
  return r.json();
}
const VALOR_API = { real: 'util', explicada: 'conocida', falsa: 'ruido' };
/* La valoración de una alerta de la API va al punto del contrato (/api/feedback) con el día simulado */
const feedbackAPI = (a, k) => fetch('/api/feedback', { method: 'POST', headers: { 'Content-Type': 'application/json' },   /* el contrato no lleva idioma */
  body: JSON.stringify({ fecha: DIA.fecha && DIA.fecha >= a._api.fecha ? DIA.fecha : a._api.fecha, alerta_id: a.alerta_id, valor: VALOR_API[k] || '' }) })
  .then(r => r.ok ? r.json() : {}).then(r => !!r.guardado).catch(() => false);
const guardarValor = (a, k) => SRV.on && a._api ? feedbackAPI(a, k)
  : SRV.on ? api('/api/interfaz/feedback', { alerta_id: a.alerta_id, valor: VALOR_API[k] || '' }).then(r => !!r.guardado).catch(() => false) : Promise.resolve(false);

const pendientes = () => ABIERTAS.filter(a => !E.hechas.has(a.alerta_id));
const altas = () => ABIERTAS.filter(a => nivelTxt(scoreDe(a)) === 'alta').length;
const partes = a => { const i = a.titulo.indexOf(': '); return i < 0 ? [a.restaurante, a.titulo] : [a.titulo.slice(0, i), a.titulo.slice(i + 2)]; };
const resumenCorto = a => { const p = a.desviacion_actual_pct ?? a.desviacion_pct; return p == null ? pct(a.desviacion_pct) : `${a.direccion === 'caída' ? 'cae' : 'sube'} ${pct(Math.abs(p))}`; };
const fraseIA = a => a.explicacion_breve || (a.explicacion || '').split('. ').slice(0, 2).join('. ').replace(/\.?$/, '.');
const KPIS = () => [
  { k: 'alertas', n: ABIERTAS.length, fmt: '', txt: 'alertas abiertas', sub: `${altas()} de prioridad alta`, ic: 'alertas' },
  { k: 'caidas', n: sumCaidas, fmt: 'eurk', txt: 'acumulados en caídas', sub: 'frente a lo habitual', ic: 'baja', cls: 'baja-tx' },
  { k: 'red', n: red4, fmt: 'pct', txt: 'la red en 4 semanas', sub: `${D.rest.length} restaurantes`, ic: 'pulso' },
  { k: 'f1', n: D.met.f1, fmt: 'dec', txt: 'F1 del detector', sub: `precisión ${coma(D.met.p)}`, ic: 'ok' }];
const fmtK = (n, f) => f === 'eurk' ? eurK(n) : f === 'pct' ? pct(n) : f === 'dec' ? coma(n) : String(n);
const LEYENDA_ESC = 'linear-gradient(90deg,var(--baja),color-mix(in oklab,var(--baja) 35%,var(--neutro)),var(--neutro),color-mix(in oklab,var(--sube) 35%,var(--neutro)),var(--sube))';
