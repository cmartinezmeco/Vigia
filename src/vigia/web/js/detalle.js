/* Detalle de una alerta: contexto, plan, panel e índice. */
/* ---------------------------------------------------------------- contexto, plan de la IA y textos */
const MOTIVO = { calendario: 'Calendario', apertura: 'Apertura', cierre: 'Cierre', reforma: 'Reformas', compartido: 'Día compartido', pequeno: 'Tamaño del canal', variabilidad: 'Variación habitual', comparables: 'Restaurantes comparables' };
function contexto(a) {
  /* alerta del día simulado: las comprobaciones vienen hechas en la propia alerta */
  if (a.motivos && a.motivos.length) return a.motivos.map(x => [MOTIVO[x.regla] || x.regla, numEs(x.texto)]);
  const out = [];
  const reto = 'comunidad_pct' in a;
  out.push([reto ? 'Toda la cadena en ' + String(a.canal).toLowerCase() : 'Restaurantes comparables', a.comparables_pct == null ? 'sin dato' : pct(a.comparables_pct) + ', ya descontado']);
  if (reto) out.push(['Restaurantes de su comunidad', a.comunidad_pct == null ? 'sin dato' : pct(a.comunidad_pct) + ', mismo canal']);
  const fest = D.fest.map(f => [f[0] + D.i0, f[1]]).filter(f => f[0] >= a.t0 && f[0] <= a.t1).map(f => f[1]);
  out.push(['Festivos en el periodo', fest.length ? fest.join(', ') + ', ajustado' : 'ninguno']);
  if (reto && a.calendario) out.push(['Calendario', 'coincide con ' + a.calendario]);
  const camp = D.camp.map(c => [c[0] + D.i0, c[1] + D.i0, c[2]]).filter(c => c[1] >= a.t0 && c[0] <= a.t1).map(c => c[2]);
  out.push(['Campañas activas', camp.length ? camp.join(', ') + ', descontada' : 'ninguna']);
  out.push(['Estacionalidad', 'incluida en lo habitual']);
  out.push(['Otros canales del local', a.canales_afectados ? 'también: ' + a.canales_afectados : (a.canal === 'Todos los canales' ? 'afecta al total del local' : 'sin ninguna alerta')]);
  return out;
}
/* comunidad, tipo de local y ubicación, si se conocen */
const lugarDetalle = a => { const r = REST.get(a.restaurante_id) || {}; return [r.com !== r.prov && r.com !== SIN_UBI ? r.com : null, r.tipTxt, r.ubiTxt && r.ubi !== 'ordinal' ? r.ubiTxt : null].filter(Boolean).map(x => ' · ' + esc(x)).join(''); };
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
      const r = await api('/api/interfaz/copilot', { pregunta: `Rehaz el plan de tres pasos para esta alerta teniendo en cuenta esta indicación: «${txt}». Responde solo con tres líneas, sin introducción, con el formato «1. Acción | detalle breve».`, alerta_id: a.alerta_id });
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

/* ---------------------------------------------------------------- panel de alerta (contenido común)
   Todas las secciones abiertas, con índice para saltar y cabeceras que pliegan. */
const SECCIONES = [['resumen', 'Resumen'], ['grafico', 'Ventas'], ['plan', 'Qué hacer'], ['ruido', 'Por qué no es ruido'], ['prioridad', 'Prioridad'], ['impacto', 'Impacto'], ['pregunta', 'Pregunta'], ['fuentes', 'Fuentes']];
const pasosPlan = plan => plan.map((p, i) => `<li data-paso="${p.k}"><span class="pp-n">${i + 1}</span><span><b>${esc(p.t)}</b>${p.d ? `<small>${esc(p.d)}</small>` : ''}</span><span class="pp-ok">${ic('ok', 14, 3)}</span></li>`).join('');
function htmlPanel(a) {
  const sc = scoreDe(a), c = colImp(a.impacto_eur), ab = a.estado === 'abierta', plan = planIA(a);
  const proyeccion = D.sinteticos && ab;
  const sec = (id, tit, cuerpo, extra = '') => `<section class="p-sec" id="ps-${id}" data-sec="${id}"><button class="p-cab" aria-expanded="true" aria-controls="pc-${id}"><span>${tit}</span><span class="p-chev">${ic('abajo', 16, 2.2)}</span></button><div class="p-cuerpo" id="pc-${id}"><div class="p-in">${extra ? `<div class="p-herr">${extra}</div>` : ''}${cuerpo}</div></div></section>`;
  return `
  <header class="p-head">
    <div class="p-top">${anillo(sc, 64, 6)}<div class="p-meta">
      <div class="p-chips"><span class="chip">${tipoTxt(a)}</span><span class="chip">${esc(a.canal)}</span>${ab ? `<span class="chip ab">Abierta · ${a.dias} días</span>` : `<span class="chip">Cerrada · ${a.dias} días</span>`}<span class="chip ${a.confianza === 'Alta' ? 'ok' : ''}">${a.confianza === 'Alta' ? ic('ok', 12, 2.8) : ''} Confianza ${String(a.confianza).toLowerCase()}</span></div>
      <h2 class="p-tit">${esc(a.titulo)}</h2>
      <div class="p-lugar">${esc(etiquetaR(a.restaurante_id))}${lugarDetalle(a)}</div></div>
      <button class="p-cerrar" data-cerrar aria-label="Cerrar">${ic('cerrar', 20)}</button></div>
    <nav class="p-indice" aria-label="Secciones de la alerta">${SECCIONES.map(([k, n], i) => `<a href="#ps-${k}" data-ir-sec="${k}" class="${i === 0 ? 'on' : ''}">${n}</a>`).join('')}</nav>
  </header>
  <div class="p-scroll">
    ${sec('resumen', 'Resumen', `
      <div class="p-ia"><span class="ia-et">${ic('chispa', 14)} <span data-ia-et>Explicación · cifras comprobadas</span></span><p class="p-expl"></p></div>
      <div class="p-hechos">
        <div><small>Diferencia</small><b class="num" style="color:${c}" data-cuenta="${a.impacto_eur}" data-fmt="eur">${eur(a.impacto_eur)}</b><small>${pct(a.desviacion_pct)} sobre lo habitual</small></div>
        <div><small>${proyeccion ? 'Si sigue igual, 4 semanas' : 'Nivel en el episodio'}</small><b class="num">${proyeccion ? eur(a.impacto_proyectado_4s_eur) : pct(a.desviacion_actual_pct)}</b><small>${proyeccion ? 'más a sumar' : 'frente a lo habitual'}</small></div>
        <div><small>Palanca</small><b class="num">${pct(a.tickets_pct)}</b><small>tickets · ticket medio ${pct(a.ticket_medio_pct)}</small></div>
        <div><small>Vendido</small><b class="num">${eurK(a.real_eur).replace('+', '')}</b><small>habitual ${eurK(a.esperado_eur).replace('+', '')}</small></div>
      </div>`)}
    ${sec('grafico', 'Ventas frente a lo habitual', `<div class="g-host" data-graf></div>
      <div class="g-ley"><span><i class="l-real"></i>Ventas</span><span><i class="l-esp"></i>Lo habitual</span><span><i class="l-banda"></i>Margen normal</span><span><i class="l-zona" style="background:${c}"></i>En alerta</span></div>`,
      `<span class="p-seg" role="group" aria-label="Detalle del gráfico"><button data-modo="semanal" class="on">Semanal</button><button data-modo="diario">Diario</button></span>`)}
    ${sec('plan', 'Qué hacer', `
      <div class="p-acciones"><button class="btn pri" data-acc="plan">${ic('chispa', 15)} Aceptar el plan de la IA</button>
        <div class="menu"><button class="btn" data-menu aria-haspopup="true" aria-expanded="false">Otras acciones ${ic('abajo', 14, 2.4)}</button>
          <div class="menu-lista" role="menu"><button role="menuitem" data-acc="asignar">Asignar a ${esc(a.zona === SIN_UBI ? 'operaciones' : a.zona)}</button><button role="menuitem" data-acc="correo">Redactar correo al gerente</button><button role="menuitem" data-acc="tarea">Crear tarea suelta</button><button role="menuitem" data-acc="posponer">Posponer 7 días</button><button role="menuitem" data-acc="explicada">Tenía explicación</button></div></div></div>
      <ol class="p-plan">${pasosPlan(plan)}</ol>
      <form class="p-pide" data-replan><label class="oculto" for="rp-${a.alerta_id}">Indicación para la IA</label><input id="rp-${a.alerta_id}" autocomplete="off" maxlength="300" placeholder="Pide un cambio: «el gerente está de vacaciones»…"><button class="btn" type="submit">${ic('chispa', 14)} Rehacer el plan</button></form>`)}
    ${sec('ruido', 'Por qué no es ruido', `<ul class="p-lista">${contexto(a).map(([k, v]) => `<li><span>${k}</span><span>${esc(v)}</span></li>`).join('')}</ul><p class="p-nota">${esc(a.confianza_motivo || '')}</p>`)}
    ${sec('prioridad', 'Por qué tiene esta prioridad', `<div data-desglose></div>
      <details class="p-pesos"><summary>Ajustar los pesos</summary><div class="pesos">${[['wi', 'Euros en juego'], ['ws', 'Severidad'], ['wp', a.comp_urgencia == null ? 'Duración' : 'Urgencia']].map(([k, n]) => `<label><span>${n}<b class="num" data-vw="${k}">${E.w[k]}</b></span><input type="range" min="0" max="100" value="${E.w[k]}" data-w="${k}"></label>`).join('')}</div></details>`)}
    ${sec('impacto', 'Impacto', `<div class="p-dos"><div><small class="et">${a.impacto_eur < 0 ? 'Lo que se ha dejado de vender' : 'Lo que se ha vendido de más'}</small><div data-acum></div><div class="p-acum-pie"></div></div>
      ${proyeccion ? `<div class="p-sim${a.impacto_eur > 0 ? ' pos' : ''}"><small class="et">${a.impacto_eur > 0 ? '¿Cuánto suma si se mantiene?' : '¿Cuánto cuesta esperar?'}</small><p>${a.impacto_eur > 0 ? 'Si sigue así durante' : 'Si se corrige dentro de'} <b class="num" data-sim-n>4 semanas</b></p><input type="range" min="1" max="12" value="4" data-sim aria-label="Semanas"><b class="p-sim-v num" data-sim-v></b><small data-sim-d></small></div>`
        : D.sinteticos ? `<div class="p-sim"><small class="et">Cómo terminó</small><p>Duró ${a.dias} días y se cerró el ${fecha(a.t1, true)}. Vigía avisó ${a.td - a.t0} días después de empezar.</p></div>`
        : '<p class="p-nota">Los importes están escalados por restaurante. Para comparar locales, consulta también la desviación porcentual.</p>'}</div>`)}
    ${sec('pregunta', 'Pregunta sobre esta alerta', `<div class="p-sug">${['¿Por qué puede ser?', '¿Ha pasado antes aquí?', 'Redacta un correo al gerente'].map(x => `<button class="chip-b" data-pq="${esc(x)}">${esc(x)}</button>`).join('')}</div>
      <form class="p-pide" data-pqf><label class="oculto" for="pq-${a.alerta_id}">Tu pregunta</label><input id="pq-${a.alerta_id}" autocomplete="off" maxlength="400" placeholder="O escribe tu pregunta sobre esta alerta…"><button class="btn" type="submit">${ic('enviar', 14)} Preguntar</button></form><div class="p-resp"></div>`)}
    ${sec('fuentes', 'De dónde sale cada cifra', `<div class="p-fuentes"><p><b>Diferencia.</b> Suma de real − esperado del ${fecha(a.t0)} al ${fecha(a.t1)}: ${eur(a.real_eur)} frente a ${eur(a.esperado_eur)}.</p><p><b>Palanca.</b> Ventas = tickets × ticket medio en el mismo periodo.</p>${D.sinteticos ? '<p><b>Proyección.</b> Desviación actual aplicada a lo habitual de las próximas 4 semanas.</p>' : ''}<p><b>Detección.</b> Comparación con lo habitual para ese restaurante y canal.</p></div>`)}
    <div class="p-valor"><b>¿Te ha servido?</b>${[['real', 'Sí, era real'], ['explicada', 'Tenía explicación'], ['falsa', 'Falsa alarma']].map(([k, n]) => `<button class="chip-b ${E.valor[a.alerta_id] === k ? 'on' : ''}" data-val="${k}">${n}</button>`).join('')}</div>
  </div>`;
}
function desglose(host, a) {
  const { wi, ws, wp } = E.w, tt = wi + ws + wp || 1, sc = scoreDe(a);
  const ci = wi * a.comp_impacto / tt, cs = ws * a.severidad / tt, cp = wp * a.persistencia / tt, s = ci + cs + cp || 1;
  const diaria = a.comp_urgencia != null;
  const p = diaria ? componentesPrioridad(a) : [ci / s * sc, cs / s * sc, cp / s * sc];
  const pl = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;
  const partesU = diaria ? [a.racha_dias != null && pl(a.racha_dias, 'día seguido en este canal', 'días seguidos en este canal'),
    a.canales_dia != null && pl(a.canales_dia, 'canal con alerta ese día', 'canales con alerta ese día'),
    a.repeticiones_recientes != null && D.prioridad_diaria && pl(a.repeticiones_recientes, `episodio previo del mismo tipo en ${D.prioridad_diaria.ventana} días`, `episodios previos del mismo tipo en ${D.prioridad_diaria.ventana} días`)].filter(Boolean) : [];
  const urgencia = diaria ? `<p class="p-nota">Urgencia ${esc(String(a.urgencia || '').toLowerCase())} el ${fecha(a.t1)}${partesU.length ? '. ' + partesU.join(' · ') : ''}.</p>` : '';
  host.innerHTML = `<div class="dg-barra"><i style="width:${p[0].toFixed(1)}%;background:var(--d1)"></i><i style="width:${p[1].toFixed(1)}%;background:var(--d2)"></i><i style="width:${p[2].toFixed(1)}%;background:var(--d3)"></i></div>
    <ul class="p-lista"><li><span><i class="dg-c" style="background:var(--d1)"></i>Euros en juego${diaria ? ' ese día' : ''} · peso ${wi}</span><b class="num">+${p[0].toFixed(1)}</b></li><li><span><i class="dg-c" style="background:var(--d2)"></i>Severidad · peso ${ws}</span><b class="num">+${p[1].toFixed(1)}</b></li><li><span><i class="dg-c" style="background:var(--d3)"></i>${diaria ? 'Urgencia' : 'Duración'} · peso ${wp}</span><b class="num">+${p[2].toFixed(1)}</b></li><li><span><b>Total</b></span><b class="num">${sc} de 100 · prioridad ${nivelTxt(sc)}</b></li></ul>${urgencia}`;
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
  let modo = modoInicial(a);
  $$('[data-modo]', root).forEach(x => x.classList.toggle('on', x.dataset.modo === modo));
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

/* Una alerta de uno o pocos días se ve mejor día a día: la media semanal esconde el pico */
const modoInicial = a => a.dias <= 3 ? 'diario' : 'semanal';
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
