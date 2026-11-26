/* Vista «Ajustes y ayuda». */
/* ---------- ajustes y guía */
function prefsHTML(fila) {
  return [fila('Tema oscuro', 'Para salas con poca luz', `<button class="sw" role="switch" aria-checked="${K.tema === 'oscuro'}" data-sw="tema" aria-label="Tema oscuro"></button>`),
  fila('Sonido al completar', 'Un tono suave al asignar o terminar', `<button class="sw" role="switch" aria-checked="${E.sonido}" data-sw="sonido" aria-label="Sonido"></button>`),
  IDIOMAS.length > 1 && fila('Idioma', 'Interfaz, alertas y asistente', `<span class="idiomas" role="radiogroup" aria-label="Idioma">${IDIOMAS.map(([k, n]) => `<button type="button" role="radio" data-idi="${k}" aria-checked="${IDI === k}" lang="${k}">${n}</button>`).join('')}</span>`),
  fila('Pesos de la prioridad', `€ ${E.w.wi} · severidad ${E.w.ws} · ${D.prioridad_diaria ? 'urgencia' : 'duración'} ${E.w.wp}`, `<button class="btn" data-pesos-def>Restablecer</button>`)].filter(Boolean).join('');
}
const GUIA = [
  ['Cómo leer una alerta', 'Cada alerta resume qué pasa en una frase, cómo va su serie frente a lo habitual y su prioridad (de 0 a 100). Al abrirla, el índice de arriba te lleva a cada sección: resumen, ventas, qué hacer, por qué no es ruido, prioridad, impacto y fuentes. Cualquier sección se pliega pulsando su título.'],
  ['Qué significa la prioridad', D.prioridad_diaria
    ? 'Combina los euros en juego, lo rara que es la desviación y la urgencia. La urgencia cuenta los días seguidos, otros canales afectados y las alertas recientes del mismo tipo.'
    : 'Combina los euros en juego, lo rara que es la desviación para ese local y cuántos días dura. Puedes cambiar el peso de cada una en la sección «Prioridad» de cualquier alerta y todo se reordena.'],
  ['El plan de la IA y las tareas', 'Cada alerta trae un plan de tres pasos. Al aceptarlo, los pasos pasan a Tareas, donde los avanzas de «Pendiente» a «Hecho».'],
  ['Buscar y filtrar', 'Escribe como hablas: «Madrid que caen», «autoking prioridad alta», «Sevilla». También puedes abrir los filtros y combinarlos.'],
  ['El asistente', 'El círculo de abajo a la derecha. Púlsalo (o pulsa /) y pregunta. Si escribes una frase sin interrogación, filtra las alertas por ti.'],
  ['La red y sus locales', 'El mapa colorea cada provincia según sus ventas frente a lo habitual y dice cuántos de sus locales tienen alerta; al pulsar una, salen sus locales en una lista. Los locales sin ubicación salen solo en la tabla y en las alertas. La tabla por niveles se despliega: comunidad, provincia y local. «Rebobinar» reproduce cómo habría avisado Vigía día a día.'],
  ['Atajos', '/ abre el asistente · Esc cierra paneles.']];
function conectarPrefs(root, rehacer) {
  $$('[data-sw]', root).forEach(b => b.onclick = () => { const on = b.getAttribute('aria-checked') !== 'true'; b.setAttribute('aria-checked', on); if (b.dataset.sw === 'tema') cambiarTema(on ? 'oscuro' : 'claro'); else { E.sonido = on; sonido(); kitGuardar(); } });
  $$('[data-idi]', root).forEach(b => b.onclick = () => { if (b.dataset.idi === IDI) return; $$('[data-idi]', root).forEach(x => x.setAttribute('aria-checked', x === b)); fijarIdioma(b.dataset.idi); });
  const p = $('[data-pesos-def]', root); if (p) p.onclick = () => { E.w = { ...(D.prioridad_diaria?.pesos || { wi: 50, ws: 30, wp: 20 }) }; aviso('Pesos restablecidos'); rehacer && rehacer(); };
}

/* ---------- Ajustes y ayuda */
function vAjustes(m) {
  m.innerHTML = `<header class="cab-vista"><div><h1 class="titulo">Ajustes y ayuda</h1><p class="sub">Preferencias de la demo y una guía rápida para leer Vigía.</p></div></header>
    <div class="aj"><section class="ventana"><h2 class="h2">Preferencias</h2>${prefsHTML((t, s, c) => `<div class="interr"><span><b>${t}</b><small>${s}</small></span>${c}</div>`)}</section>
    <section class="ventana ayuda"><h2 class="h2">Guía rápida</h2>${GUIA.map(([t, p], i) => `<details ${i ? '' : 'open'}><summary>${t}</summary><p>${p}</p></details>`).join('')}</section></div>`;
  conectarPrefs(m, () => rehacer(vAjustes));
}
