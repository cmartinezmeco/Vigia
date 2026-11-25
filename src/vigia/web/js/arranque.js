/* Rutas, riel de secciones y puesta en marcha. Va el último: arranca la app. */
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
