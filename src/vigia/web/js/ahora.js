/* «Lo que se está moviendo ahora» (Hoy): los cambios de nivel, de tendencia y los movimientos de zona abiertos o
   recientes (D.tipos, de tipos.py). Los días atípicos siguen en la lista y el briefing del día. */
const TIPO_TXT = {
  movimiento_zona: { n: 'Movimiento de zona', pl: 'Zonas', def: 'Una comunidad entera lleva varias semanas por encima o por debajo de lo habitual. No es de un local: es de toda la zona.' },
  cambio_tendencia: { n: 'Cambio de tendencia', pl: 'Tendencias', def: 'Las ventas se alejan poco a poco de lo habitual, semana tras semana.' },
  cambio_nivel: { n: 'Cambio de nivel', pl: 'Niveles', def: 'Desde un día concreto el local vende a otro nivel y se queda ahí.' },
};
const CAMBIOS = (D.tipos || []).filter(x => x.t1 <= D.hoy);
const TIPO_ID = new Map(CAMBIOS.map(x => [x.id, x]));
const AHORA = { filtro: 'todo', ver: 6 };
/* lo que cuenta como activo: abierto el último día y no repetido dentro de un movimiento de su zona */
const tiposActivos = () => CAMBIOS.filter(x => x.abierta && !x.en_zona);

/* rejilla tenue de pantalla: tres líneas horizontales */
const rejillaTipo = (W, H) => [0.25, 0.5, 0.75].map(f => `<line x1="0" x2="${W}" y1="${(H * f).toFixed(1)}" y2="${(H * f).toFixed(1)}" class="ah-rej"/>`).join('');

function sparkTipo(x, W = 260, H = 64) {
  const uid = `ah${x.id}-${W}`;
  if (x.ambito !== 'local') {
    const v = x.sem, n = v.length, lim = Math.max(4, ...v.map(y => Math.abs(y ?? 0))), bw = W / n, y0 = H / 2;
    return `<svg class="ah-sp" viewBox="0 0 ${W} ${H}" width="100%" height="${H}" preserveAspectRatio="none" aria-hidden="true">
      ${rejillaTipo(W, H)}<line x1="0" x2="${W}" y1="${y0}" y2="${y0}" class="ah-0"/>${v.map((y, i) => {
        if (y == null) return '';
        const h = Math.abs(y) / lim * (H / 2 - 3), en = x.semA[i] + 6 >= x.t0 && x.semA[i] <= x.t1, w = Math.max(1, bw * 0.62);
        return `<rect x="${(i * bw + (bw - w) / 2).toFixed(1)}" y="${(y > 0 ? y0 - h : y0).toFixed(1)}" width="${w.toFixed(1)}" height="${Math.max(1, h).toFixed(1)}" rx="${Math.min(2.5, w / 3).toFixed(1)}" class="${y < 0 ? 'ah-b' : 'ah-s'}${en ? ' en' : ''}"/>`;
      }).join('')}</svg>`;
  }
  const r = x.r, e = x.e, N = r.length;
  /* media semanal para que se vea la forma y no el vaivén de cada día de la semana */
  const suave = a => a.map((_, i) => { const s = a.slice(Math.max(0, i - 3), i + 4).filter(v => v != null); return s.length ? s.reduce((p, q) => p + q, 0) / s.length : null; });
  const rs = suave(r), es = suave(e), lims = rs.concat(es).filter(v => v != null), lo = Math.min(...lims) * 0.92, top = Math.max(...lims) * 1.05;
  /* margen a los lados para que el punto del último día no quede cortado */
  const mx = W * 0.025, X = i => mx + i * (W - 2 * mx) / Math.max(1, N - 1), Y = v => H - 6 - (v - lo) / Math.max(1, top - lo) * (H - 12);
  const lin = a => { let d = '', dentro = false; a.forEach((v, i) => { if (v == null) { dentro = false; return; } d += (dentro ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(v).toFixed(1); dentro = true; }); return d; };
  const a0 = Math.max(0, x.t0 - x.i0), a1 = Math.min(N - 1, x.t1 - x.i0);
  /* área bajo las ventas: el trazo cerrado hasta el suelo en cada tramo con datos */
  const area = a => lin(a).split('M').filter(Boolean).map(t => { const p = t.split('L'); const x0 = p[0].split(' ')[0], x1 = p[p.length - 1].split(' ')[0]; return `M${x0} ${H}L${t}L${x1} ${H}Z`; }).join('');
  const ult = rs.reduce((k, v, i) => v != null ? i : k, -1);
  const col = x.sube ? 'sube' : 'baja';
  return `<svg class="ah-sp" viewBox="0 0 ${W} ${H}" width="100%" height="${H}" preserveAspectRatio="none" aria-hidden="true">
    <defs><linearGradient id="${uid}-a" x1="0" y1="0" x2="0" y2="1"><stop offset="0" class="ah-ga0"/><stop offset="1" class="ah-ga1"/></linearGradient>
      <linearGradient id="${uid}-t" x1="0" y1="0" x2="0" y2="1"><stop offset="0" class="ah-gt0 ${col}"/><stop offset="1" class="ah-gt1 ${col}"/></linearGradient></defs>
    ${rejillaTipo(W, H)}
    <rect x="${X(a0).toFixed(1)}" y="0" width="${Math.max(2, (a1 >= N - 1 ? W : X(a1)) - X(a0)).toFixed(1)}" height="${H}" fill="url(#${uid}-t)"/>
    <line x1="${X(a0).toFixed(1)}" x2="${X(a0).toFixed(1)}" y1="0" y2="${H}" class="ah-ini ${col}"/>
    <path d="${area(rs)}" fill="url(#${uid}-a)"/>
    <path d="${lin(es)}" class="ah-e"/><path d="${lin(rs)}" class="ah-r"/>
    ${ult >= 0 ? (() => { const px = X(ult).toFixed(1), py = Y(rs[ult]).toFixed(1); return `<line x1="${px}" x2="${px}" y1="${py}" y2="${py}" class="ah-halo"/><line x1="${px}" x2="${px}" y1="${py}" y2="${py}" class="ah-pt"/>`; })() : ''}</svg>`;
}

function cartaTipo(x) {
  const T = TIPO_TXT[x.tipo];
  return `<button type="button" class="ah-c ${x.sube ? 'sube' : 'baja'}" data-tipo-id="${x.id}">
    <span class="ah-et"><span class="ah-chip t-${x.tipo}">${T.n}</span>${x.abierta ? '<span class="ah-ab">Sigue</span>' : '<span class="ah-ce">Cerrado</span>'}${x.en_zona ? '<span class="ah-zn">Parte de su zona</span>' : ''}</span>
    <b class="ah-t">${esc(x.titulo)}</b>
    <span class="ah-m">${x.ambito === 'local' ? esc(canalTxt(x.canal)) + ' · ' : `${x.locales} locales · `}desde el ${fecha(x.t0)} · ${x.dias} días</span>
    ${sparkTipo(x)}
    <span class="ah-n"><span><b class="num ${x.sube ? 'sube-tx' : 'baja-tx'}">${eurK(x.eur)}</b><small>Acumulado</small></span><span class="num">${pct(x.pct)} en ventas</span></span></button>`;
}

function pintarAhora() {
  const h = $('#hoy-ahora'); if (!h) return;
  const act = tiposActivos(), cuenta = t => act.filter(x => x.tipo === t).length;
  const lista = AHORA.filtro === 'todo' ? act : act.filter(x => x.tipo === AHORA.filtro);
  const seg = [['todo', 'Todo', act.length], ...Object.entries(TIPO_TXT).map(([k, v]) => [k, v.pl, cuenta(k)])];
  h.innerHTML = `<div class="cab-v"><h2 class="h2">Lo que se está moviendo ahora</h2>
      <span class="sub">${act.length ? `${act.length} ${act.length === 1 ? 'cambio sigue abierto' : 'cambios siguen abiertos'} · zonas, tendencias y cambios de nivel de las últimas semanas` : 'Ningún cambio sostenido abierto: solo días sueltos, abajo'}</span></div>
    <div class="ah-seg" role="group" aria-label="Qué tipo de cambio">${seg.map(([k, t, n]) => `<button type="button" data-ah="${k}" class="${AHORA.filtro === k ? 'on' : ''}">${t} <span class="num">${n}</span></button>`).join('')}</div>
    ${lista.length ? `<div class="ah-g">${lista.slice(0, AHORA.ver).map(cartaTipo).join('')}</div>` : '<p class="vacio">Nada de este tipo en las últimas semanas.</p>'}
    ${lista.length > AHORA.ver ? `<div class="ah-mas"><button type="button" class="btn" data-ah-mas>Ver los ${lista.length}</button></div>` : ''}`;
  $$('[data-ah]', h).forEach(b => b.onclick = () => { AHORA.filtro = b.dataset.ah; AHORA.ver = 6; pintarAhora(); });
  const mas = $('[data-ah-mas]', h); if (mas) mas.onclick = () => { AHORA.ver = 999; pintarAhora(); };
  $$('[data-tipo-id]', h).forEach(b => b.onclick = () => abrirTipo(b.dataset.tipoId));
}

/* Frente a una revisión semanal con los mismos avisos que Vigía (ventaja.py): cuándo lo habría visto */
function semanaTxt(x) {
  const s = x.semanal; if (!s) return '';
  const regla = `una revisión semanal que avisa cuando la semana cerrada se sale más de un ${dec(s.umbral, 1)} % ${['', 'una', 'dos', 'tres', 'cuatro'][s.semanas] || s.semanas} ${s.semanas === 1 ? 'semana' : 'semanas seguidas'}, con los mismos avisos al año que Vigía`;
  let txt;
  if (s.t == null) txt = x.abierta ? `Con ${regla}, aún no se habría visto.` : `Con ${regla}, no se habría visto.`;
  else if (s.dias > 0) txt = `Con ${regla}, se habría visto el ${fecha(s.t)}: Vigía avisó <b>${s.dias} ${s.dias === 1 ? 'día' : 'días'} antes</b>${s.eur ? `, con ${eur(s.eur)} en juego en ese tiempo` : ''}.`;
  else if (s.dias === 0) txt = `Con ${regla}, se habría visto el mismo día que avisó Vigía.`;
  else txt = `Con ${regla}, se habría visto el ${fecha(s.t)}, ${-s.dias} ${s.dias === -1 ? 'día' : 'días'} antes que Vigía.`;
  return `<p class="ah-f-sem">${ic('reloj', 16, 2.2)}<span><b>¿Y sin Vigía?</b>${txt}</span></p>`;
}

/* Ficha de un cambio o una zona: qué pasa, el gráfico grande, qué conviene revisar y qué significa el tipo */
function abrirTipo(id) {
  const x = TIPO_ID.get(id); if (!x) return;
  let d = $('#ficha-tipo');
  if (!d) { d = document.createElement('dialog'); d.id = 'ficha-tipo'; d.className = 'ah-ficha'; document.body.appendChild(d); d.addEventListener('click', ev => { if (ev.target === d) d.close(); }); }
  const T = TIPO_TXT[x.tipo], R = x.rid ? REST.get(x.rid) : null;
  d.innerHTML = `<div class="ah-f-in"><button type="button" class="ib ah-x" aria-label="Cerrar" data-cerrar>${ic('cerrar', 18, 2.4)}</button>
    <span class="ah-et"><span class="ah-chip t-${x.tipo}">${T.n}</span>${x.abierta ? '<span class="ah-ab">Sigue</span>' : `<span class="ah-ce">Cerrado el ${fecha(x.t1)}</span>`}</span>
    <h2 class="ah-f-t">${esc(x.titulo)}</h2>
    <p class="ah-f-s">${x.ambito === 'local' ? `${esc(R ? R.n : x.rid)} · ${esc(canalTxt(x.canal))} · ${esc(lugarTxt(x.com))}` : `${x.locales} locales`} · Vigía avisó el ${fecha(x.td)}</p>
    <div class="ah-f-n"><div><small>Impacto en ventas</small><b class="num ${x.sube ? 'sube-tx' : 'baja-tx'}">${eur(x.eur, true)}</b><span>acumulado desde el ${fecha(x.t0)}</span></div>
      <div><small>Desviación en ventas</small><b class="num">${pct(x.pct)}</b><span>${x.ambito === 'local' ? 'últimas dos semanas' : 'en conjunto'}</span></div>
      <div><small>Lleva</small><b class="num">${x.dias} días</b><span>desde el ${fecha(x.t0)}</span></div></div>
    <div class="ah-f-g">${sparkTipo(x, 640, 190)}</div>
    <p class="ah-f-ley">${x.ambito === 'local' ? '<span><i class="l-r"></i>Ventas (media de 7 días)</span><span><i class="l-e"></i>Lo habitual</span><span><i class="l-t' + (x.sube ? ' sube' : '') + '"></i>Tramo del cambio</span>' : '<span>Cada barra es una semana de toda la comunidad frente a lo habitual; las marcadas, las del movimiento</span>'}</p>
    <p class="ah-f-x">${esc(x.texto)}</p>
    ${semanaTxt(x)}
    <p class="p-rec">${ic('lupa', 16, 2.4)}<span><b>Qué conviene revisar</b>${esc(x.revisar)}</span></p>
    <p class="ah-f-def"><b>${T.n}.</b> ${T.def}</p></div>`;
  $('[data-cerrar]', d).onclick = () => d.close();
  d.showModal();
}
