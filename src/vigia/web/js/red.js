/* Vista «La red»: matriz por niveles, calendario y rebobinar. */
/* ---------------------------------------------------------------- matriz por niveles (comunidad → provincia → local) */
function matrizNiveles(host, o = {}) {
  const abiertos = new Set(o.abiertos || []);
  const marcasMes = {}; let prev = ''; D.semA.forEach((a, i) => { const m = mes(a); if (m !== prev) { marcasMes[i] = m; prev = m; } });
  const celdas = (v, nivel) => v.map((x, i) => `<i data-i="${i}" data-v="${x == null ? '' : x.toFixed(1)}" style="background:${tono(x)}"></i>`).join('');
  const fila = (cls, id, nombre, extra, v, m4, ab, plegable, abierto) => `<div class="mn-f ${cls}${abierto ? ' abierto' : ''}" data-id="${id}" ${plegable ? 'role="button" tabindex="0" aria-expanded="' + abierto + '"' : ''}>
      <span class="mn-n">${plegable ? `<span class="mn-flecha">${ic('dcha', 13, 2.4)}</span>` : '<span class="mn-flecha"></span>'}<span class="mn-t">${esc(nombre)}</span><small>${extra}</small></span>
      ${celdas(v)}<span class="mn-p ${(m4 ?? 0) < -3 ? 'baja-tx' : (m4 ?? 0) > 3 ? 'sube-tx' : ''}">${pct(m4, 1)}</span><span class="mn-ab">${ab ? `<b>${ab}</b>` : ''}</span></div>`;
  function pintar() {
    let h = `<div class="mn-f mn-cab"><span class="mn-n">${o.cab || 'Comunidad · provincia · local'}</span>${D.sem.map((_, i) => `<span>${marcasMes[i] || ''}</span>`).join('')}<span class="mn-p">4 sem.</span><span class="mn-ab" title="Alertas abiertas">${ic('alertas', 12)}</span></div>`;
    COMUNIDADES.forEach(p => {
      h += fila('mn-pais', p.id, p.n, p.k + ' locales', p.v, p.m4, p.ab, true, abiertos.has(p.id));
      if (!abiertos.has(p.id)) return;
      p.regiones.forEach(g => {
        h += fila('mn-reg', g.id, g.n, g.k + ' loc.', g.v, g.m4, g.ab, true, abiertos.has(g.id));
        if (!abiertos.has(g.id)) return;
        g.locales.map(r => MAT.get(r.id)).filter(Boolean).sort((a, b) => (a.m4 ?? 0) - (b.m4 ?? 0)).forEach(f => { h += fila('mn-loc', f.id, f.n, REST.get(f.id).tipTxt || '', f.v, f.m4, f.ab, false, false); });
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
/* Los tipos que haya en los datos, con los del reto primero; sin dato de maestro, «Sin clasificar» */
const porTipologia = () => {
  const claves = [...Object.keys(TIPOLOGIA), ...new Set(D.rest.map(r => r.tipTxt ? r.tip : null))].filter((k, i, xs) => xs.indexOf(k) === i);
  return claves.map(k => {
    const rs = D.rest.filter(r => (r.tipTxt ? r.tip : null) === k), ids = new Set(rs.map(r => r.id));
    return { n: k == null ? 'Sin clasificar' : TIPOLOGIA[k] || k, locales: rs.length, v: media(rs.map(r => r.m4)), ab: ABIERTAS.filter(a => ids.has(a.restaurante_id)).length };
  }).filter(x => x.locales);
};

/* ---------- La red: mapa grande con rebobinar flotante; tipos de local en círculo */
function vRed(m) {
  m.innerHTML = `<header class="cab-vista"><div><h1 class="titulo">La red</h1><p class="sub">De lo general a lo concreto: comunidad → provincia → local. Nada se pierde; solo se pliega.</p></div></header>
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
        <section class="ventana"><h2 class="h2">Por tipo de local</h2><p class="sub">Ventas de las últimas 4 semanas frente a lo habitual</p><div class="marcas">${porTipologia().map(x => gauge({ n: pct(x.v), fmt: 'texto', sinContar: true, cls: x.v < 0 ? 'baja-tx' : 'sube-tx', txt: x.n, sub: `${x.locales} locales · ${x.ab ? x.ab + (x.ab === 1 ? ' abierta' : ' abiertas') : 'sin alertas'}`, f: 1, col: 'url(#gEsc)', marca: (x.v + 5) / 10, ext: ['−5', '+5'], peq: true })).join('')}</div></section>
        <section class="ventana"><h2 class="h2" id="rb-tit">Abiertas</h2><p class="sub" id="rb-s"></p><div class="lis" id="rb-lista"></div></section>
      </div>
    </div>
    <section class="ventana"><div class="cab-v"><h2 class="h2">Semana a semana, por niveles</h2><span class="sub">pulsa una comunidad o una provincia para desplegarla</span></div><div id="mz" style="overflow-x:auto"></div></section>`;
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
      $('#rb-lista').innerHTML = x.abiertas.slice(0, 6).map(y => `<button type="button" class="r" data-r="${y.rid}"><span class="anillo-mini" style="--v:${y.sc}">${y.sc}</span><span><b>${esc(nombreR(y.rid))}</b><small>${esc((REST.get(y.rid) || {}).prov || '')} · ${esc(y.canal)} · ${tipoTxt(y)}</small></span><span class="v num" style="color:${colImp(y.imp)}">${eurK(y.imp)}</span></button>`).join('') || '<p class="sub">Nada abierto ese día.</p>';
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
