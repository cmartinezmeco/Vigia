/* Vista «Alertas»: listado de alertas. */
/* ---------- Alertas: tarjetas de cristal; se busca y filtra desde el asistente */
function vAlertas(m) {
  m.innerHTML = `<header class="cab-vista"><div><h1 class="titulo">Alertas</h1><p class="sub" id="al-n"></p></div>
      <div class="acc"><label class="orden-alertas">Ordenar por <select id="al-orden"><option value="prioridad">Prioridad</option><option value="desviacion">Desviación (%)</option></select></label><button type="button" class="btn" id="b-filt2">${ic('filtro', 16)} Filtros</button><button type="button" class="btn" id="b-buscar">${ic('lupa', 16)} Buscar</button></div></header>
    <div class="activos" id="activos"></div><div class="mosaico" id="mos"></div>`;
  $('#b-filt2', m).onclick = ev => { ev.stopPropagation(); verFiltros(!K.verFiltros); };
  $('#b-buscar', m).onclick = () => { const b = $('.bot-btn'); if (b && b.getAttribute('aria-expanded') !== 'true') b.click(); };
  $('#al-orden', m).onchange = () => pintarMosaico(false);
  pintarMosaico(true);
}
function pintarMosaico(animar) {
  const host = $('#mos'); if (!host) return; const L = listaAlertas($('#al-orden')?.value), ab = L.filter(x => x.a.estado === 'abierta'), ce = L.filter(x => x.a.estado !== 'abierta'), act = filtrosActivos();
  $('#al-n').textContent = `${L.length === 1 ? '1 alerta' : L.length + ' alertas'}${act.length ? ' con tus filtros' : ''}. Pulsa una para abrirla; la prioridad es el número del anillo.${D.sinteticos ? '' : ' Los importes están escalados por restaurante.'}`;
  $('#activos').innerHTML = act.map(k => `<span class="f-activo">${esc(NOMBRE_F[k](E.filtro[k]))}<button type="button" data-quita="${k}" aria-label="Quitar">${ic('cerrar', 11, 3)}</button></span>`).join('') + (act.length ? `<button type="button" class="chip-b" data-quita="*">Limpiar</button>` : '');
  conectarQuitar($('#activos'), () => { sincronizarFiltros(); pintarOrnamento(); pintarMosaico(true); });
  const t = ({ a, sc }, i) => `<button type="button" class="tarj${animar ? ' entra' : ''}${a.estado === 'abierta' ? ' abierta' : ''}" data-id="${a.alerta_id}" style="animation-delay:${Math.min(i, 12) * 35}ms">
      <span class="fila">${anillo(sc, 54, 5)}<span class="t">${esc(a.titulo)}</span></span>
      <span class="meta">${a.estado === 'abierta' ? `<span class="chip ab">Abierta · ${a.dias} d</span>` : `<span>${fecha(a.t0)} – ${fecha(a.t1)}</span>`}<span>${tipoTxt(a)} · ${esc(a.canal)}</span><span class="lugar">${esc(etiquetaR(a.restaurante_id))}</span>${E.hechas.has(a.alerta_id) ? `<span class="chip ok">${ic('ok', 10, 3)} Plan en marcha</span>` : ''}</span>
      <span class="pie"><span class="imp num" style="color:${colImp(a.impacto_eur)}">${eurK(a.impacto_eur)} · ${pct(a.desviacion_pct)}</span>${spark(a, 160, 40)}</span></button>`;
  const tarjetas = (lista, inicio) => {
    const grupos = new Map();
    for (const item of lista) {
      const { a } = item;
      const clave = D.sinteticos ? a.alerta_id : `${a.restaurante_id}|${a.t1}`;
      if (!grupos.has(clave)) grupos.set(clave, []);
      grupos.get(clave).push(item);
    }
    let i = inicio;
    return [...grupos.values()].map(grupo => {
      if (new Set(grupo.map(({ a }) => a.canal)).size < 2) return grupo.map(item => t(item, i++)).join('');
      const { a } = grupo[0];
      return `<section class="grupo-canales"><h3>${esc(etiquetaR(a.restaurante_id))} · ${fecha(a.t1)}</h3>${grupo.map(item => t(item, i++)).join('')}</section>`;
    }).join('');
  };
  host.classList.toggle('quieto', !animar);
  host.innerHTML = L.length ? (ab.length ? `<h2 class="grupo-e">Abiertas · ${ab.length}</h2>${tarjetas(ab, 0)}` : '') + (ce.length ? `<h2 class="grupo-e">Cerradas · ${ce.length}</h2>${tarjetas(ce, ab.length)}` : '')
    : '<div class="ventana vacio"><b>Ninguna alerta con esos filtros.</b><br>Prueba a quitar alguno o escribe otra cosa.</div>';
  $$('.tarj', host).forEach(b => {
    b.onclick = () => abrirAlerta(b.dataset.id, b);
    b.onpointermove = ev => { const r = b.getBoundingClientRect(); b.style.setProperty('--mx', ev.clientX - r.left + 'px'); b.style.setProperty('--my', ev.clientY - r.top + 'px'); };
    b.addEventListener('animationend', () => b.classList.remove('entra'), { once: true });
  });
}
