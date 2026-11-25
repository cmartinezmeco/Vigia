/* Mapa por regiones. */
/* ---------------------------------------------------------------- mapa por regiones con zoom
   Vista general: una burbuja por región (tamaño = nº de locales, color = desviación, halo = alertas abiertas).
   Al pulsar una región, el mapa se acerca y aparecen sus locales. */
function mapaRed(host, o = {}) {
  const st = { foco: null, vb: VB.slice(), valorLoc: o.valorLoc || (r => r.m4), valorReg: o.valorReg || (g => g.m4), abLoc: o.abLoc || (r => r.ab > 0), abReg: o.abReg || (g => g.ab > 0) };
  host.classList.add('mapa-red');
  const kmax = Math.max(...REGIONES.map(g => g.k));
  host.innerHTML = `<svg class="m-svg" viewBox="${VB.join(' ')}" role="img" aria-label="Mapa de la red por regiones">
      <defs><radialGradient id="halo-${host.id}"><stop offset="0" stop-color="var(--halo, var(--baja))" stop-opacity=".55"/><stop offset="1" stop-color="var(--halo, var(--baja))" stop-opacity="0"/></radialGradient></defs>
      <path class="m-otros" d="${D.mapa.otros}"/><path class="m-propios" d="${D.mapa.propios}"/>
      <g class="m-halos"></g><g class="m-locs"></g><g class="m-regs"></g></svg>
    <div class="m-barra"><button class="m-volver" hidden>${ic('izq', 15)} Toda la red</button><span class="m-tit"></span></div>`;
  const svg = $('.m-svg', host), gR = $('.m-regs', host), gL = $('.m-locs', host), gH = $('.m-halos', host);
  const esc1 = () => st.vb[2] / VB[2];
  function pintar(anim) {
    host.classList.toggle('sin-anim', !anim); host.classList.toggle('con-foco', !!st.foco);
    const s = esc1(), foco = st.foco, now = performance.now(), fP = `animation-delay:-${(now % 2400).toFixed(0)}ms`, fH = `animation-delay:-${(now % 3200).toFixed(0)}ms`;
    gH.innerHTML = foco ? '' : REGIONES.filter(g => st.abReg(g)).map(g => `<circle class="m-halo" style="${fH}" cx="${g.x}" cy="${g.y}" r="${(22 + 14 * Math.sqrt(g.k / kmax)) * s * 1.6}" fill="url(#halo-${host.id})"/>`).join('');
    gR.innerHTML = foco ? '' : REGIONES.map((g, i) => {
      const rr = (11 + 16 * Math.sqrt(g.k / kmax)), v = st.valorReg(g);
      return `<g class="m-reg" data-g="${g.id}" tabindex="0" role="button" aria-label="${esc(g.n)}: ${g.k} locales, ${pct(v)}" style="--d:${i * 30}ms">
        <circle class="m-burb" cx="${g.x}" cy="${g.y}" r="${rr}" fill="${tono(v)}"/>
        ${st.abReg(g) ? `<circle class="m-pulso" style="${fP}" cx="${g.x}" cy="${g.y}" r="${rr}"/>` : ''}
        <text x="${g.x}" y="${g.y + 4}" class="m-num">${g.k}</text>
        <text x="${g.x}" y="${g.y + rr + 14}" class="m-nom">${esc(g.n)}</text></g>`;
    }).join('');
    gL.innerHTML = !foco ? '' : REGIONES.find(g => g.id === foco).locales.map((r, i) => {
      const [x, y] = PX(r), v = st.valorLoc(r), rr = 6.5 * s * 1.7;
      return `<g class="m-loc" data-r="${r.id}" style="--d:${i * 40}ms">${st.abLoc(r) ? `<circle class="m-pulso" style="${fP}" cx="${x}" cy="${y}" r="${rr}"/>` : ''}<circle class="m-punto" cx="${x}" cy="${y}" r="${rr}" fill="${tono(v)}" stroke-width="${1.5 * s}"/><text x="${x}" y="${y - rr - 4 * s}" class="m-nomloc" style="font-size:${11 * s * 1.05}px;stroke-width:${3 * s}px">${esc(r.n.replace(/^(BK|PLK|TH) /, ''))}</text></g>`;
    }).join('');
    $('.m-volver', host).hidden = !foco;
    $('.m-tit', host).textContent = foco ? REGIONES.find(g => g.id === foco).n + ' · ' + REGIONES.find(g => g.id === foco).k + ' locales' : (o.titulo || REGIONES.length + ' regiones · ' + D.rest.length + ' locales');
  }
  function animarVB(dest) {
    const ini = st.vb.slice(), t0 = performance.now(), dur = MOV ? 650 : 1;
    const paso = now => { const k = Math.min(1, (now - t0) / dur), e = k < .5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2; st.vb = ini.map((v, i) => v + (dest[i] - v) * e); svg.setAttribute('viewBox', st.vb.map(v => v.toFixed(2)).join(' ')); if (k < 1) requestAnimationFrame(paso); else pintar(true); };
    requestAnimationFrame(paso);
  }
  function enfocar(id) {
    tip.fuera(); st.foco = id; const g = REGIONES.find(x => x.id === id), pts = g.locales.map(PX);
    const x0 = Math.min(...pts.map(p => p[0])), x1 = Math.max(...pts.map(p => p[0])), y0 = Math.min(...pts.map(p => p[1])), y1 = Math.max(...pts.map(p => p[1]));
    let w = Math.max(70, (x1 - x0) * 2.2), h = w * VB[3] / VB[2]; h = Math.max(h, (y1 - y0) * 2.2); w = h * VB[2] / VB[3];
    gR.innerHTML = gH.innerHTML = ''; animarVB([(x0 + x1) / 2 - w / 2, (y0 + y1) / 2 - h / 2, w, h]); o.alEnfocar && o.alEnfocar(g);
  }
  function general() { tip.fuera(); st.foco = null; gL.innerHTML = ''; animarVB(VB.slice()); o.alEnfocar && o.alEnfocar(null); }
  host.addEventListener('click', ev => {
    const g = ev.target.closest('.m-reg'), l = ev.target.closest('.m-loc');
    if (g) enfocar(g.dataset.g); else if (l) o.alLocal && o.alLocal(REST.get(l.dataset.r));
    else if (ev.target.closest('.m-volver')) general();
  });
  host.addEventListener('keydown', ev => { const g = ev.target.closest('.m-reg'); if (g && (ev.key === 'Enter' || ev.key === ' ')) { ev.preventDefault(); enfocar(g.dataset.g); } });
  host.addEventListener('pointermove', ev => {
    const g = ev.target.closest('.m-reg'), l = ev.target.closest('.m-loc');
    if (g) { const x = REGIONES.find(r => r.id === g.dataset.g); tip.ver(`<b>${esc(x.n)}</b> · ${PAIS[x.pais]}<br>${x.k} locales · ${pct(st.valorReg(x))}<br>${x.ab ? x.ab + ' con alerta abierta' : 'sin alertas abiertas'}<br><small>Pulsa para acercarte</small>`, ev.clientX, ev.clientY); }
    else if (l) { const r = REST.get(l.dataset.r); tip.ver(`<b>${esc(r.n)}</b><br>${MARCA_N[r.m]} · ${esc(r.tip)}<br>${pct(st.valorLoc(r))}${r.ab ? '<br>Alerta abierta' : ''}`, ev.clientX, ev.clientY); }
    else tip.fuera();
  });
  host.addEventListener('pointerleave', () => tip.fuera());
  pintar(true);
  return { pintar, enfocar, general, set(k, f) { st[k] = f; pintar(false); }, estado: st };
}
