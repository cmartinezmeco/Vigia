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

/* Transición entre vistas con la View Transitions API cuando existe */
function vt(fn) { if (MOV && document.startViewTransition) return document.startViewTransition(fn); fn(); return null; }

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
