/* Mapa por provincias. */
/* ---------------------------------------------------------------- mapa por provincias
   Vista general: cada provincia con su contorno, coloreada por su desviación; el número son sus locales con alerta.
   Al pulsar una, el mapa se acerca y sus locales salen en una lista. No se pinta un punto por local: los datos
   son anónimos y solo dicen la provincia, así que cualquier posición sería inventada. */
const FUERA_MAPA = D.rest.length - EN_MAPA.reduce((s, g) => s + g.k, 0);
function mapaRed(host, o = {}) {
  const VB0 = PROV_MAPA.vb, st = { foco: null, todos: false, vb: VB0.slice(), valorLoc: o.valorLoc || (r => r.m4), valorReg: o.valorReg || (g => g.m4), abLoc: o.abLoc || (r => r.ab > 0), abReg: o.abReg || (g => g.ab > 0) };
  const geo = g => PROV_MAPA.prov[g.geo], [rx0, ry0, rx1, ry1] = PROV_MAPA.canarias, conDatos = new Set(EN_MAPA.map(g => g.geo));
  host.classList.add('mapa-red');
  host.innerHTML = `<svg class="m-svg" viewBox="${VB0.join(' ')}" role="group" aria-label="Mapa de España por provincias">
      <g class="m-sin">${Object.entries(PROV_MAPA.prov).filter(([k]) => !conDatos.has(k)).map(([, p]) => `<path d="${p.d}"/>`).join('')}</g>
      <rect class="m-rec" x="${rx0}" y="${ry0}" width="${rx1 - rx0}" height="${ry1 - ry0}" rx="10"/><g class="m-regs"></g><g class="m-nums"></g></svg>
    <div class="m-barra"><button class="m-volver" hidden>${ic('izq', 15)} Toda la red</button><span class="m-tit"></span></div><div class="m-panel" hidden></div>`;
  const svg = $('.m-svg', host), gR = $('.m-regs', host), gN = $('.m-nums', host), panel = $('.m-panel', host);
  const region = id => EN_MAPA.find(g => g.id === id), alertasDe = g => g.locales.filter(r => st.abLoc(r)).length;
  /* nombres en pequeño: de la provincia más grande a la más pequeña, y solo donde no pisan a otro nombre ni a un número */
  function nombres() {
    const TAM = 9, cajas = EN_MAPA.filter(g => alertasDe(g)).map(g => { const [x, y] = geo(g).c; return [x - 13, y - 13, x + 13, y + 13]; });
    const area = g => { const b = geo(g).b; return (b[2] - b[0]) * (b[3] - b[1]); };
    return EN_MAPA.slice().sort((a, b) => area(b) - area(a)).map(g => {
      const [x, y] = geo(g).c, b = geo(g).b, w = g.n.length * TAM * .6, con = alertasDe(g) > 0;
      if (w > (b[2] - b[0]) * 1.15 && b[2] - b[0] > 14) return '';
      for (const dy of con ? [22, -17, 30] : [3, 12, -8]) {
        const c = [x - w / 2 - 1, y + dy - TAM, x + w / 2 + 1, y + dy + 2];
        if (c[3] > VB0[1] + VB0[3] || cajas.some(k => c[0] < k[2] && c[2] > k[0] && c[1] < k[3] && c[3] > k[1])) continue;
        cajas.push(c); return `<text class="m-nom" x="${x}" y="${y + dy}">${esc(g.n)}</text>`;
      }
      return '';
    }).join('');
  }
  function pintar(anim) {
    const foco = st.foco;
    host.classList.toggle('sin-anim', !anim); host.classList.toggle('con-foco', !!foco);
    gR.innerHTML = EN_MAPA.map(g => {
      const p = geo(g), v = st.valorReg(g), n = alertasDe(g), mini = p.b[2] - p.b[0] < 14;
      const color = v == null ? 'var(--neutro)' : tono(v);
      return `<g class="m-reg${v == null ? ' sin-datos' : ''}${g.id === foco ? ' foco' : ''}" data-g="${g.id}" tabindex="${foco ? -1 : 0}" role="button" aria-label="${esc(g.n)}: ${g.k} locales, ${v == null ? 'sin datos comparables' : pct(v)}${n ? `, ${n} con alerta` : ''}">${mini ? `<circle class="m-burb" cx="${p.c[0]}" cy="${p.c[1]}" r="9" fill="${color}"/>` : `<path class="m-burb" d="${p.d}" fill="${color}"/>`}</g>`;
    }).join('');
    gN.innerHTML = foco ? '' : nombres() + EN_MAPA.map(g => {
      const n = alertasDe(g), [x, y] = geo(g).c; if (!n) return '';
      return `<g class="m-al"><circle class="m-pulso" cx="${x}" cy="${y}" r="11"/><circle class="m-disco" cx="${x}" cy="${y}" r="${n > 9 ? 13 : 11}"/><text class="m-num" x="${x}" y="${y + 4.4}">${n}</text></g>`;
    }).join('');
    const g = foco && region(foco);
    $('.m-volver', host).hidden = !foco;
    $('.m-tit', host).textContent = g ? `${g.n} · ${g.k} ${g.k === 1 ? 'local' : 'locales'}` : o.titulo || `${EN_MAPA.length} provincias · ${D.rest.length - FUERA_MAPA} locales${FUERA_MAPA ? ` · ${FUERA_MAPA} sin ubicación` : ''}`;
    panel.hidden = !g; if (g) pintarLocales(g);
  }
  /* los locales de la provincia: con alerta primero, agrupados por ubicación (centro comercial, centro ciudad…) */
  function pintarLocales(g) {
    const n = alertasDe(g), ver = st.todos || !n ? g.locales : g.locales.filter(r => st.abLoc(r)), arriba = $('.mp-lista', panel)?.scrollTop || 0;
    const orden = (a, b) => st.abLoc(b) - st.abLoc(a) || (st.valorLoc(a) ?? 0) - (st.valorLoc(b) ?? 0);
    const grupos = new Map(); ver.slice().sort(orden).forEach(r => { const k = r.ubiTxt || 'Sin clasificar'; if (!grupos.has(k)) grupos.set(k, []); grupos.get(k).push(r); });
    panel.innerHTML = `<div class="mp-cab"><b>${esc(g.n)}</b><span>${n ? `${n} de ${g.k} con alerta` : `${g.k} ${g.k === 1 ? 'local' : 'locales'}, ninguno con alerta`}</span>
        <div class="mp-bot">${n ? `<button type="button" data-todos="0" aria-pressed="${!st.todos}">Con alerta</button><button type="button" data-todos="1" aria-pressed="${st.todos}">Todos</button>` : ''}<button type="button" data-ver>Ver sus alertas ${ic('dcha', 12, 2.4)}</button></div></div>
      <div class="mp-lista">${[...grupos].map(([k, rs]) => `<h4>${esc(k)} · ${rs.length}</h4><div class="mp-rej">${rs.map(r => `<button type="button" class="m-loc${st.abLoc(r) ? ' al' : ''}" data-r="${r.id}" title="${esc([r.n, r.tipTxt, r.tamTxt && 'tamaño ' + r.tamTxt.toLowerCase()].filter(Boolean).join(' · '))}"><i style="background:${tono(st.valorLoc(r))}"></i><span>${esc(r.n.split(' · ')[0])}</span><em class="num">${pct(st.valorLoc(r), 0)}</em></button>`).join('')}</div>`).join('')}</div>`;
    $('.mp-lista', panel).scrollTop = arriba;
  }
  function animarVB(dest) {
    const ini = st.vb.slice(), t0 = performance.now(), dur = MOV ? 650 : 1;
    const paso = now => { const k = Math.min(1, (now - t0) / dur), e = k < .5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2; st.vb = ini.map((v, i) => v + (dest[i] - v) * e); svg.setAttribute('viewBox', st.vb.map(v => v.toFixed(2)).join(' ')); if (k < 1) requestAnimationFrame(paso); };
    requestAnimationFrame(paso);
  }
  function enfocar(id) {
    tip.fuera(); const g = region(id); if (!g) return;
    st.foco = id; st.todos = false;
    const [x0, y0, x1, y1] = geo(g).b, ancho = host.clientWidth > 620;
    /* la provincia queda en el hueco que deja la lista: a la izquierda o, en móvil, arriba */
    let w = Math.max(ancho ? 190 : 120, (x1 - x0) * (ancho ? 2.7 : 1.5)), h = w * VB0[3] / VB0[2];
    h = Math.max(h, (y1 - y0) * (ancho ? 1.5 : 2.8)); w = h * VB0[2] / VB0[3];
    animarVB([(x0 + x1) / 2 - w * (ancho ? .27 : .5), (y0 + y1) / 2 - h * (ancho ? .5 : .24), w, h]); pintar(false); o.alEnfocar && o.alEnfocar(g);
  }
  function general() { tip.fuera(); st.foco = null; animarVB(VB0.slice()); pintar(false); o.alEnfocar && o.alEnfocar(null); }
  host.addEventListener('click', ev => {
    const g = ev.target.closest('.m-reg'), l = ev.target.closest('.m-loc'), t = ev.target.closest('[data-todos]');
    if (l) { const r = REST.get(l.dataset.r); if (o.alertaDe) return o.alertaDe(r, l); const a = ABIERTAS.find(x => x.restaurante_id === r.id); a ? abrirAlerta(a.alerta_id, l) : o.alLocal && o.alLocal(r); }
    else if (t) { st.todos = t.dataset.todos === '1'; pintarLocales(region(st.foco)); }
    else if (ev.target.closest('[data-ver]')) { E.filtro = { prov: region(st.foco).n }; sincronizarFiltros(); pintarOrnamento(); location.hash = 'alertas'; }
    else if (ev.target.closest('.m-volver')) general();
    else if (g) enfocar(g.dataset.g);
  });
  host.addEventListener('keydown', ev => { const g = ev.target.closest('.m-reg'); if (g && (ev.key === 'Enter' || ev.key === ' ')) { ev.preventDefault(); enfocar(g.dataset.g); } else if (ev.key === 'Escape' && st.foco) { ev.stopPropagation(); general(); } });
  host.addEventListener('pointermove', ev => {
    const g = ev.target.closest('.m-reg');
    if (!g || ev.pointerType === 'touch') return tip.fuera();
    const x = region(g.dataset.g), n = alertasDe(x);
    tip.ver(`<b>${esc(x.n)}</b>${x.com !== x.n ? ' · ' + esc(x.com) : ''}<br>${x.k} locales · ${pct(st.valorReg(x))}<br>${n ? n + ' con alerta abierta' : 'sin alertas abiertas'}${st.foco ? '' : '<br><small>Pulsa para ver sus locales</small>'}`, ev.clientX, ev.clientY);
  });
  host.addEventListener('pointerleave', () => tip.fuera());
  pintar(true);
  return { pintar, enfocar, general, set(k, f) { st[k] = f; clearTimeout(st.tm); st.tm = setTimeout(() => host.isConnected && pintar(false), 0); }, estado: st };
}
