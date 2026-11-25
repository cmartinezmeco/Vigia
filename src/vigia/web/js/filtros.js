/* Filtros: en lenguaje natural, por botones y la barra de búsqueda. */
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
