/* Vista «Hoy»: cifras en arcos, simulador y briefing. */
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

/* ---------- Hoy: el mapa manda; cifras en círculo al lado; briefing en baraja */
function vInicio(m) {
  const pend = pendientes(), tot4 = Math.abs(sumCaidas) + Math.abs(ritmoCaidas * 4);
  m.innerHTML = `<header class="saludo-e"><div><span class="eti">${ic('reloj', 12)} Datos hasta el ${fecha(D.hoy, true)} · ${D.rest.length} restaurantes${D.sinteticos ? ' · sintéticos' : ''}</span>
      <h1 class="saludo">Buenos días. <span class="realce">${pend.length ? `Hoy hay ${pend.length} ${pend.length === 1 ? 'cosa' : 'cosas'} que mirar.` : 'La bandeja está al día.'}</span></h1></div>
      <div class="acc"><button class="btn pri" id="b-brief">${ic('chispa', 15)} Empezar el briefing</button><a class="btn" href="#red">Abrir la red ${ic('dcha', 14, 2.2)}</a></div></header>
    <div class="fila-heroe">
      <section class="ventana v-mapa" aria-label="Mapa de la red"><div class="mapa-lienzo" id="mapa-i"></div>
        <div class="ley-flota abajo"><span class="esc"><small>cae</small><i style="background:${LEYENDA_ESC}"></i><small>sube</small></span><span><i class="pul"></i>alerta abierta</span><span>número = locales con alerta</span></div>
        <p class="pista-m">Pulsa una provincia para ver sus locales.</p><span class="asa" aria-hidden="true"></span></section>
      <section class="ventana v-cifras" aria-label="Hoy en cifras"><h2 class="h2">Hoy en cifras</h2><div class="gauges">
        ${gauge({ n: ABIERTAS.length, txt: 'alertas abiertas', sub: `${altas()} de prioridad alta`, f: altas() / Math.max(1, ABIERTAS.length), col: 'url(#gradAnillo)' })}
        ${gauge({ n: sumCaidas, fmt: 'eurk', cls: 'baja-tx', txt: 'acumulados en caídas', sub: D.sinteticos ? `de ${eurK(-tot4)} si siguen 4 semanas` : 'frente a lo habitual · euros escalados', f: Math.abs(sumCaidas) / Math.max(1, D.sinteticos ? tot4 : Math.abs(sumCaidas)), col: 'url(#gBajaH)' })}
        ${gauge({ n: red4, fmt: 'pct', txt: 'la red en 4 semanas', sub: 'frente a lo habitual', f: 1, col: 'url(#gEsc)', marca: (red4 + 5) / 10, ext: ['−5', '+5'] })}
        ${D.met.f1 == null ? gauge({ n: '—', fmt: 'texto', sinContar: true, txt: 'F1 del detector', sub: 'sin etiquetas para medirlo', f: 0, col: 'url(#gOk)' }) : gauge({ n: D.met.f1, fmt: 'dec', txt: 'F1 del detector', sub: `precisión ${coma(D.met.p)}`, f: D.met.f1, col: 'url(#gOk)' })}</div></section>
    </div>
    <section class="ventana v-brief" id="guia" aria-label="Briefing de hoy"></section>
    <div class="fila3${D.sinteticos ? '' : ' sin-proyeccion'}">
      <section class="ventana"><div class="cab-v"><h2 class="h2">Semana a semana</h2><span class="sub">toda la red frente a lo habitual</span></div><div id="sem"></div></section>
      ${D.sinteticos ? `<section class="ventana v-sim"><h2 class="h2">¿Y si no hacemos nada?</h2><p class="sub">Gira el dial: semanas sin actuar sobre las ${caidasAb.length} caídas abiertas.</p><div class="dial" id="dial"></div><p class="sub pie">más, sobre los <b>${eur(sumCaidas)}</b> ya perdidos</p></section>` : ''}
      <section class="ventana" id="t-mini"></section>
    </div>
    <section class="ventana"><div class="cab-v"><h2 class="h2">Pulso por comunidad</h2><span class="sub">despliega una comunidad para ver sus provincias</span></div><div id="mz" class="matriz-pulso"></div></section>`;
  contar($('.v-cifras', m)); animarGauges(m);
  MAPA = mapaRed($('#mapa-i', m), { alLocal: consulta });
  pintarGuia(); pintarTareasMini();
  if (D.sinteticos) dialSim($('#dial', m));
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
