/* Filtros: en lenguaje natural, por botones y la barra de búsqueda. */
/* ---------------------------------------------------------------- filtros en lenguaje natural */
const ordenados = xs => [...new Set(xs)].filter(Boolean).sort((a, b) => (a === SIN_UBI) - (b === SIN_UBI) || a.localeCompare(b, 'es'));
const PROVS = ordenados(D.rest.map(r => r.prov)), COMS = ordenados(D.rest.map(r => r.com));
/* de la más larga a la más corta: «Castilla y León» antes que «León» */
const buscaLugar = (s, xs) => xs.slice().sort((a, b) => b.length - a.length).find(p => s.includes(sinTilde(p)));
function filtroNatural(q) {
  let s = sinTilde(q); const f = {}, partes = [];
  const pone = (k, v, t) => { f[k] = v; partes.push(t); };
  const pr = s.match(/prioridad (alta|media|baja)/);
  if (pr) { s = s.replace(pr[0], ''); pone('prio', pr[1], 'prioridad ' + pr[1]); } else if (/\balta\b|urgente|high|urgent/.test(s)) pone('prio', 'alta', 'prioridad alta');
  if (/centro comercial/.test(s)) pone('ubi', 'mall', 'centro comercial'); else if (/turistic/.test(s)) pone('ubi', 'touristic', 'zona turística'); else if (/centro ciudad|centro de la ciudad/.test(s)) pone('ubi', 'city-center', 'centro ciudad');
  if (/food court/.test(s)) pone('tip', 'fc', 'food court'); else if (/edificio propio/.test(s)) pone('tip', 'fs', 'edificio propio');
  /* «Madrid» es la provincia; la comunidad, si se escribe su nombre completo y no es el de una provincia */
  const cm = buscaLugar(s, COMS.filter(c => !PROVS.includes(c)));
  if (cm) { s = s.replace(sinTilde(cm), ''); pone('com', cm, cm); }
  const pv = buscaLugar(s, PROVS); if (pv) pone('prov', pv, pv);
  const canal = /autoking|\bauto\b|drive/.test(s) ? 'Autoking' : /domicilio|delivery|reparto/.test(s) ? 'Domicilio' : /\bsala\b/.test(s) ? 'Sala' : null;
  if (canal) pone('canal', canal, canal);
  if (/caen|caida|baja|pierde|menos|caem|queda|perde|calan|calo|drop|fall|down|losing|declin/.test(s)) pone('dir', -1, 'caídas');
  else if (/suben|subida|mejora|crece|mas\b|sobem|melhora|cresc|salgono|miglior|rise|rising|up\b|grow|improv/.test(s)) pone('dir', 1, 'subidas');
  if (/abiert|abert|apert|open/.test(s)) pone('estado', 'abierta', 'abiertas');
  if (/cerrad|fechad|chius|closed/.test(s)) pone('estado', 'cerrada', 'cerradas');
  f.txt = partes.join(' · ');
  return f;
}
function aplicarFiltro(lista, f) {
  return lista.filter(a => {
    const r = REST.get(a.restaurante_id) || {};
    return (!f.com || r.com === f.com) && (!f.prov || a.provincia === f.prov) && (!f.canal || a.canal === f.canal) && (!f.tip || r.tip === f.tip) && (!f.tam || r.tam === f.tam) && (!f.ubi || r.ubi === f.ubi)
      && (!f.dir || (a.direccion === 'subida' ? 1 : -1) === +f.dir) && (!f.estado || (f.estado === 'abierta') === (a.estado === 'abierta')) && (!f.prio || nivelTxt(scoreDe(a)) === f.prio);
  });
}

/* ---------- filtros: las opciones salen de los datos; un grupo sin opciones no se pinta */
const opciones = (k, mapa) => Object.entries(mapa).filter(([v]) => D.rest.some(r => r[k] === v));
const provinciasDe = com => com ? ordenados(D.rest.filter(r => r.com === com).map(r => r.prov)) : PROVS;
const FILTROS = [
  ['com', 'Comunidad', () => COMS.map(c => [c, c]), 'Todas'],
  ['prov', 'Provincia', () => provinciasDe(E.filtro.com).map(p => [p, p]), 'Todas'],
  ['canal', 'Canal', () => ['Sala', 'Domicilio', 'Autoking'].filter(c => D.todas.some(x => x[10] === c)).map(c => [c, c])],
  ['prio', 'Prioridad', () => [['alta', 'Alta'], ['media', 'Media'], ['baja', 'Baja']]],
  ['dir', 'Tipo', () => [[-1, 'Caída'], [1, 'Subida']]],
  ['tam', 'Tamaño', () => opciones('tam', TAMANO)],
  ['tip', 'Tipo de local', () => opciones('tip', TIPOLOGIA)],
  ['ubi', 'Ubicación', () => opciones('ubi', UBICACION)]];
const NOMBRE_F = { estado: v => v === 'abierta' ? 'Abiertas' : 'Cerradas', com: v => v, prov: v => v, canal: v => v, dir: v => +v < 0 ? 'Caídas' : 'Subidas', prio: v => 'Prioridad ' + v, tip: v => TIPOLOGIA[v] || v, tam: v => 'Tamaño ' + (TAMANO[v] || v).toLowerCase(), ubi: v => UBICACION[v] || v };
const filtrosActivos = () => Object.keys(NOMBRE_F).filter(k => E.filtro[k] != null && E.filtro[k] !== '');
const listaAlertas = (orden = 'prioridad') => repuntuar(aplicarFiltro(TOP, E.filtro)).sort((x, y) =>
  (y.a.estado === 'abierta') - (x.a.estado === 'abierta') ||
  (orden === 'desviacion' ? Math.abs(y.a.desviacion_pct) - Math.abs(x.a.desviacion_pct) : 0) || y.sc - x.sc);
const filtroOn = (k, v) => String(E.filtro[k]) === String(v);
/* boton: (k, v, texto, on) → html de una opción; grupo: (título, html, k) → html. Los de lista larga van en un desplegable */
function filtrosHTML(boton, grupo) {
  return FILTROS.map(([k, n, ops, todas]) => {
    const os = ops(); if (!os.length) return '';
    return grupo(n, todas ? `<select class="sel-f" data-fs="${k}" aria-label="${n}"><option value="">${todas}</option>${os.map(([v, t]) => `<option value="${esc(v)}"${filtroOn(k, v) ? ' selected' : ''}>${esc(t)}</option>`).join('')}</select>`
      : os.map(([v, t]) => boton(k, v, t, filtroOn(k, v))).join(''), k);
  }).join('');
}
function conectarFiltros(root, alCambiar) {
  $$('[data-fk]', root).forEach(b => b.onclick = () => {
    const k = b.dataset.fk, v = k === 'dir' ? +b.dataset.fv : b.dataset.fv; E.filtro[k] = filtroOn(k, v) ? undefined : v; E.filtro.q = '';
    $$(`[data-fk="${k}"]`, root).forEach(x => { const on = filtroOn(k, x.dataset.fv); x.classList.toggle('on', on); x.setAttribute('aria-pressed', on); });
    alCambiar(true);
  });
  $$('[data-fs]', root).forEach(s => s.onchange = () => {
    const k = s.dataset.fs; E.filtro[k] = s.value || undefined; E.filtro.q = '';
    if (k === 'com') { if (!provinciasDe(E.filtro.com).includes(E.filtro.prov)) delete E.filtro.prov; pintarProvincias(root); }
    alCambiar(true);
  });
}
/* la lista de provincias depende de la comunidad elegida */
function pintarProvincias(root = document) {
  const s = $('[data-fs=prov]', root); if (!s) return;
  s.innerHTML = '<option value="">Todas</option>' + provinciasDe(E.filtro.com).map(p => `<option value="${esc(p)}">${esc(p)}</option>`).join(''); s.value = E.filtro.prov || '';
}
function sincronizarFiltros(root = document) {
  $$('[data-fk]', root).forEach(x => { const on = filtroOn(x.dataset.fk, x.dataset.fv); x.classList.toggle('on', on); x.setAttribute('aria-pressed', on); });
  pintarProvincias(root); $$('[data-fs]', root).forEach(s => { s.value = E.filtro[s.dataset.fs] || ''; });
}
function conectarBusqueda(input, alCambiar) { let tm; input.oninput = () => { clearTimeout(tm); tm = setTimeout(() => { E.filtro = { ...filtroNatural(input.value), q: input.value }; sincronizarFiltros(); alCambiar(true); }, 220); }; }
function conectarQuitar(root, alCambiar) { $$('[data-quita]', root).forEach(b => b.onclick = () => { if (b.dataset.quita === '*') E.filtro = {}; else delete E.filtro[b.dataset.quita]; E.filtro.q = ''; alCambiar(false, true); }); }

/* ---------- barra flotante: buscar y filtrar desde cualquier vista */
function pintarOrnamento() {
  const act = filtrosActivos(), q = $('#oq')?.value ?? (E.filtro.q || '');
  $('#barra-o').innerHTML = `<span class="lupa">${ic('lupa', 19)}</span>${act.length ? `<span class="act">${act.map(k => `<span>${esc(NOMBRE_F[k](E.filtro[k]))}<button type="button" data-quita="${k}" aria-label="Quitar ${esc(NOMBRE_F[k](E.filtro[k]))}">${ic('cerrar', 10, 3)}</button></span>`).join('')}</span>` : ''}
    <label class="oculto" for="oq">Buscar alertas</label><input id="oq" autocomplete="off" placeholder="Busca o filtra: «Madrid que caen», «autoking prioridad alta»…">
    <button type="button" class="ib" id="b-filt" aria-expanded="${K.verFiltros}" aria-controls="panel-f" aria-label="Filtros">${ic('filtro', 18)}${act.length ? '<i class="pt"></i>' : ''}</button>`;
  const inp = $('#oq'); inp.value = q;
  conectarBusqueda(inp, () => { const f = document.activeElement === inp, p = inp.selectionStart; pintarOrnamento(); if (f) { $('#oq').focus(); $('#oq').setSelectionRange(p, p); } alFiltrar(); });
  conectarQuitar($('#barra-o'), () => { sincronizarFiltros(); pintarOrnamento(); alFiltrar(); });
  $('#b-filt').onclick = ev => { ev.stopPropagation(); verFiltros(!K.verFiltros); };
}
function verFiltros(on) { K.verFiltros = on; $('#panel-f').classList.toggle('on', on); $('#b-filt')?.setAttribute('aria-expanded', on); }
function pintarFiltros() {
  $('#filtros').innerHTML = filtrosHTML((k, v, t, on) => `<button type="button" class="chip-b ${on ? 'on' : ''}" data-fk="${k}" data-fv="${v}" aria-pressed="${on}">${t}</button>`, (n, ops, k) => `<div class="fg g-${k}"><h4>${n}</h4><div class="ops">${ops}</div></div>`);
  conectarFiltros($('#filtros'), () => { pintarOrnamento(); alFiltrar(); });
}
function alFiltrar() { if (K.vista !== 'alertas') location.hash = 'alertas'; else pintarMosaico(true); }
