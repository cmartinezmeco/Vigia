/* Piezas visuales compartidas: iconos, anillos, gráficos y barras. */
/* ---------------------------------------------------------------- piezas visuales */
const IC = {
  inicio: '<path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"/>',
  alertas: '<path d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10 21h4"/>',
  red: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
  tareas: '<rect x="3" y="4" width="18" height="17" rx="2"/><path d="M8 10l2 2 4-4M8 16h8"/>',
  ajustes: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1A1.7 1.7 0 0 0 4.6 9a1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
  chispa: '<path d="M12 3l1.9 5.8L20 10l-5 3.6L16.8 20 12 16.4 7.2 20 9 13.6 4 10l6.1-1.2z"/>',
  ok: '<path d="M5 12l5 5L20 7"/>', cerrar: '<path d="M6 6l12 12M18 6L6 18"/>', abajo: '<path d="M6 9l6 6 6-6"/>', dcha: '<path d="M9 6l6 6-6 6"/>', izq: '<path d="M15 6l-6 6 6 6"/>',
  lupa: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>', filtro: '<path d="M3 5h18l-7 8v6l-4 2v-8z"/>', play: '<path d="M7 4l13 8-13 8z"/>', pausa: '<path d="M7 4h4v16H7zM14 4h4v16h-4z"/>',
  luna: '<path d="M20 14A8 8 0 1 1 10 4a6 6 0 0 0 10 10z"/>', sol: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  enviar: '<path d="M4 12l16-8-6 16-2-7z"/>', mas: '<circle cx="5" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="19" cy="12" r="1.6"/>', ayuda: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .8-1 1.5V14M12 17v.5"/>',
  baja: '<path d="M12 5v14M5 12l7 7 7-7"/>', sube: '<path d="M12 19V5M5 12l7-7 7 7"/>', reloj: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>', copiar: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/>',
  pulso: '<path d="M3 12h4l3-7 4 14 3-7h4"/>', volver: '<path d="M9 14L4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-3"/>', mapa: '<path d="M9 4L3 6v14l6-2 6 2 6-2V4l-6 2z"/><path d="M9 4v14M15 6v14"/>', capas: '<path d="M12 3l9 5-9 5-9-5z"/><path d="M3 13l9 5 9-5"/>',
};
const ic = (k, s = 18, w = 2) => `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${IC[k]}</svg>`;

/* Anillo de prioridad con el número dentro */
function anillo(sc, size = 46, grosor = 5, col) {
  const r = (size - grosor) / 2, c = 2 * Math.PI * r, f = Math.max(0, Math.min(1, sc / 100));
  const nivel = nivelTxt(sc);
  const color = col || (nivel === 'alta' ? 'var(--anillo-alta, var(--baja))' : nivel === 'media' ? 'var(--anillo-media, var(--ac))' : 'var(--anillo-baja, var(--tx3))');
  return `<span class="anillo-p" style="width:${size}px;height:${size}px" aria-label="Prioridad ${sc} de 100"><svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" aria-hidden="true"><circle cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="var(--pista, rgba(127,127,127,.18))" stroke-width="${grosor}"/><circle class="arco" cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="${color}" stroke-width="${grosor}" stroke-linecap="round" stroke-dasharray="${c.toFixed(1)}" stroke-dashoffset="${(c * (1 - f)).toFixed(1)}" style="--c:${c.toFixed(1)}" transform="rotate(-90 ${size / 2} ${size / 2})"/></svg><b>${sc}</b></span>`;
}

function linea(arr, W, H, lo, hi, pad = 0) {
  const n = arr.length, sx = (W - 2 * pad) / Math.max(1, n - 1); let d = '', pen = false;
  for (let i = 0; i < n; i++) { const v = arr[i]; if (v == null) { pen = false; continue; } d += (pen ? 'L' : 'M') + (pad + i * sx).toFixed(1) + ' ' + (H - pad - (v - lo) / (hi - lo || 1) * (H - 2 * pad)).toFixed(1); pen = true; }
  return d;
}
let _gid = 0;
function spark(a, W = 110, H = 34) {
  const S0 = serie(a); if (!S0) return '';
  const r = suave(S0.r), e = suave(S0.e), N = r.length, xs = r.concat(e).filter(v => v != null), lo = Math.min(...xs) * .9, hi = Math.max(...xs) * 1.04, sx = W / (N - 1);
  const zx = Math.max(0, a.t0 - S0.i0) * sx, zr = Math.min(N - 1, a.t1 - S0.i0) * sx, id = 'sp' + (++_gid), col = colImp(a.impacto_eur), dl = linea(r, W, H, lo, hi, 1);
  return `<svg class="spark" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" aria-hidden="true"><defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${col}" stop-opacity=".35"/><stop offset="1" stop-color="${col}" stop-opacity="0"/></linearGradient></defs><rect x="${zx.toFixed(1)}" y="0" width="${Math.max(0, zr - zx).toFixed(1)}" height="${H}" fill="${col}" opacity=".08"/><path d="${dl}L${W - 1} ${H}L1 ${H}Z" fill="url(#${id})"/><path d="${linea(e, W, H, lo, hi, 1)}" fill="none" stroke="var(--tx3)" stroke-width="1" stroke-dasharray="2 3"/><path d="${dl}" fill="none" stroke="${col}" stroke-width="1.6" stroke-linejoin="round"/></svg>`;
}

const tip = (() => { let el; const g = () => el || (el = $('#tip')); return { ver(html, x, y) { const t = g(); t.innerHTML = html; t.classList.add('on'); const w = t.offsetWidth, h = t.offsetHeight; t.style.left = Math.min(innerWidth - w - 8, x + 14) + 'px'; t.style.top = Math.max(8, y - h - 12) + 'px'; }, fuera() { g().classList.remove('on'); } }; })();

function contar(root) {
  $$('[data-cuenta]', root).forEach(el => {
    const v = +el.dataset.cuenta, f = el.dataset.fmt, fmt = x => f === 'eur' ? eur(x) : f === 'eurk' ? eurK(x) : f === 'pct' ? pct(x) : f === 'dec' ? coma(x) : Math.round(x).toString();
    if (!MOV) { el.textContent = fmt(v); return; }
    const t0 = performance.now(), dur = 1000;
    const paso = now => { const k = Math.min(1, (now - t0) / dur), e = 1 - Math.pow(1 - k, 4); el.textContent = fmt(v * e); if (k < 1) requestAnimationFrame(paso); };
    requestAnimationFrame(paso);
  });
}

/* Gráfico de área con degradado. modo: 'semanal' (suavizado) o 'diario'. */
function area(host, a, o = {}) {
  const S = serie(a), modo = o.modo || 'semanal', H = o.H || 260, ce = getComputedStyle(host), hueco = parseFloat(ce.paddingLeft) + parseFloat(ce.paddingRight) || 0;
  host.innerHTML = '<div class="graf"></div>';
  const cg = getComputedStyle(host.firstChild), caja = ['marginLeft', 'marginRight', 'paddingLeft', 'paddingRight', 'borderLeftWidth', 'borderRightWidth'].reduce((s, k) => s + (parseFloat(cg[k]) || 0), 0);
  const W = Math.max(160, Math.floor((host.clientWidth || 640) - hueco - caja));
  const r = modo === 'semanal' ? suave(S.r) : S.r, e = modo === 'semanal' ? suave(S.e) : S.e, N = r.length;
  const k = (modo === 'semanal' ? .7 : 1.4) * (S.sd || 0), sup = e.map(v => v == null ? null : v + k), inf = e.map(v => v == null ? null : Math.max(0, v - k));
  const hi = Math.max(...r.concat(sup).filter(v => v != null)) * 1.1, lo = 0;
  const X = i => i * W / (N - 1), Y = v => H - (v - lo) / (hi - lo) * H, dx = Math.max(6, W / Math.max(1, N - 1));
  let banda = ''; for (let i = 0; i < N; i++) if (sup[i] != null) banda += (banda ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(sup[i]).toFixed(1);
  for (let i = N - 1; i >= 0; i--) if (inf[i] != null) banda += 'L' + X(i).toFixed(1) + ' ' + Y(inf[i]).toFixed(1); banda += 'Z';
  const t0 = Math.max(0, a.t0 - S.i0), td = Math.min(N - 1, a.td - S.i0), t1 = Math.min(N - 1, a.t1 - S.i0);
  const paso = Math.pow(10, Math.floor(Math.log10(hi / 3))), st = paso * Math.ceil(hi / 4 / paso);
  let ejes = ''; for (let v = st; v < hi; v += st) ejes += `<div class="g-rej" style="top:${Y(v)}px"></div><div class="g-y" style="top:${Y(v)}px">${v.toLocaleString('es-ES')}</div>`;
  for (let i = 0; i < N; i++) if (dt(S.i0 + i).getUTCDate() === 1) ejes += `<div class="g-x" style="left:${X(i)}px;${X(i) > W - 24 ? 'transform:translateX(-100%)' : ''}">${mes(S.i0 + i)}</div>`;
  { const filas = [-1e9, -1e9]; (o.sinFest ? [] : D.fest).map(f => [f[0] + D.i0 - S.i0, f[1]]).filter(f => f[0] >= 0 && f[0] < N).sort((p, q) => p[0] - q[0]).forEach(f => {
      const w = f[1].length * 6 + 18, x = X(f[0]), ini = Math.max(0, Math.min(W - w, x - w / 2)), fila = filas.findIndex(fin => ini > fin + 6);
      if (fila < 0) return; filas[fila] = ini + w;
      ejes += `<div class="g-fest" style="left:${ini.toFixed(0)}px;bottom:${4 + fila * 24}px;transform:none" title="${esc(f[1])}"><i style="left:${(x - ini).toFixed(0)}px"></i>${esc(f[1])}</div>`; }); }
  const id = 'ga' + (++_gid), col = colImp(a.impacto_eur), dr = linea(r, W, H, lo, hi), clave = a.alerta_id + modo + (o.clave || '');
  const dibujar = MOV && !E.dibujadas.has(clave); E.dibujadas.add(clave);
  host.innerHTML = `<div class="graf${dibujar ? ' crece' : ''}"><div class="g-lienzo" style="position:relative;height:${H}px">${ejes}
    <svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" preserveAspectRatio="none" role="img" aria-label="Ventas ${modo === 'semanal' ? 'suavizadas' : 'diarias'} frente a lo habitual">
      <defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="var(--area1, ${col})" stop-opacity=".55"/><stop offset=".7" stop-color="var(--area2, ${col})" stop-opacity=".08"/><stop offset="1" stop-color="var(--area2, ${col})" stop-opacity="0"/></linearGradient>
      <linearGradient id="${id}z" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${col}" stop-opacity=".16"/><stop offset="1" stop-color="${col}" stop-opacity=".02"/></linearGradient></defs>
      <rect x="${(X(t0) - dx / 2).toFixed(1)}" y="0" width="${(X(t1) - X(t0) + dx).toFixed(1)}" height="${H}" fill="url(#${id}z)"/>
      <path d="${banda}" fill="var(--banda)"/>
      <path class="g-area" d="${dr}L${W} ${H}L0 ${H}Z" fill="url(#${id})"/>
      ${(() => { let d = ''; for (let i = t0; i <= t1; i++) if (r[i] != null && e[i] != null) d += (d ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(r[i]).toFixed(1); for (let i = t1; i >= t0; i--) if (r[i] != null && e[i] != null) d += 'L' + X(i).toFixed(1) + ' ' + Y(e[i]).toFixed(1);
        if (t0 === t1 && r[t0] != null && e[t0] != null) return `<rect class="g-brecha" x="${(X(t0) - dx / 2).toFixed(1)}" y="${Math.min(Y(r[t0]), Y(e[t0])).toFixed(1)}" width="${dx.toFixed(1)}" height="${Math.max(2, Math.abs(Y(r[t0]) - Y(e[t0]))).toFixed(1)}" fill="${col}"/>`;
        return d ? `<path class="g-brecha" d="${d}Z" fill="${col}"/>` : ''; })()}
      <path d="${linea(e, W, H, lo, hi)}" fill="none" stroke="var(--tx3)" stroke-width="1.5" stroke-dasharray="5 5"/>
      <path class="g-linea" pathLength="1" d="${dr}" fill="none" stroke="var(--linea, var(--tx))" stroke-width="${modo === 'semanal' ? 2.6 : 1.8}" stroke-linejoin="round" stroke-linecap="round"/>
      <line x1="${X(td)}" x2="${X(td)}" y1="0" y2="${H}" stroke="var(--tx)" stroke-width="1" stroke-dasharray="2 3"/>
    </svg>
    ${(() => {
      const w0 = 74, wd = 150, x0 = X(t0), xd = X(td), l0 = x0 - w0 < 0 ? 'der' : 'izq', ld = xd + wd > W ? 'izq' : 'der';
      const caja = (x, w, l) => l === 'izq' ? [x - w, x] : [x, x + w], b0 = caja(x0, w0, l0), bd = caja(xd, wd, ld);
      const choca = b0[0] < bd[1] + 8 && bd[0] < b0[1] + 8;
      const et = (x, l, html) => `<div class="g-anot ${l}" style="left:${x.toFixed(0)}px">${html}</div>`;
      /* «empieza / Vigía avisa N días después» solo tiene sentido con anomalías fabricadas, cuyo inicio se conoce.
         Con datos reales se marca solo el tramo en alerta. */
      if (!D.sinteticos) return et(xd, ld, `<b style="color:${col}">${fecha(a.td)}</b>${a.td === a.t0 ? 'día de la alerta' : `en alerta desde el ${fecha(a.t0)}`}`);
      const tD = `<b>${fecha(a.td)} · Vigía avisa</b>${a.td - a.t0} días después`;
      return choca ? et(xd, ld, `<b><span style="color:${col}">${fecha(a.t0)} empieza</span></b>${tD}`)
        : et(x0, l0, `<b style="color:${col}">${fecha(a.t0)}</b>empieza`) + et(xd, ld, tD);
    })()}
    <div class="g-guia"></div><div class="g-bola"></div></div></div>`;
  const g = $('.graf', host), guia = $('.g-guia', g), bola = $('.g-bola', g), lienzo = $('svg', g);
  g.addEventListener('pointermove', ev => {
    const b = lienzo.getBoundingClientRect(), i = Math.max(0, Math.min(N - 1, Math.round((ev.clientX - b.left) / b.width * (N - 1))));
    if (r[i] == null) return; g.classList.add('activo');
    guia.style.left = X(i) + 'px'; bola.style.left = X(i) + 'px'; bola.style.top = Y(r[i]) + 'px';
    const d = dt(S.i0 + i), dif = e[i] ? (r[i] / e[i] - 1) * 100 : null;
    tip.ver(`<b>${modo === 'semanal' ? 'Semana en torno al ' : DSEM[d.getUTCDay()] + ' '}${fecha(S.i0 + i)}</b><br>Real ${eur(r[i])}${modo === 'semanal' ? '/día' : ''}<br>Lo habitual ${eur(e[i])}${dif != null ? '<br><b>' + pct(dif) + '</b>' : ''}`, ev.clientX, ev.clientY);
  });
  g.addEventListener('pointerleave', () => { tip.fuera(); g.classList.remove('activo'); });
}

/* Lo perdido acumulado (escalado al impacto oficial) + proyección */
function acumulado(host, a, H = 120) {
  const S = serie(a), off = Math.max(0, a.t0 - S.i0), fin0 = Math.min(S.r.length - 1, a.t1 - S.i0);
  let c = 0; const acc = [0]; for (let i = off; i <= fin0; i++) { if (S.r[i] != null && S.e[i] != null) c += S.r[i] - S.e[i]; acc.push(c); }
  if (c && a.impacto_eur) { const f = a.impacto_eur / c; for (let i = 0; i < acc.length; i++) acc[i] *= f; c = a.impacto_eur; }
  const proy = D.sinteticos && a.estado === 'abierta' ? (a.impacto_proyectado_4s_eur || 0) : 0, tot = acc.length + (proy ? 28 : 0), fin = c + proy;
  const W = Math.max(240, host.clientWidth || 380), lo = Math.min(0, fin, ...acc) * 1.12, hi = Math.max(0, fin, ...acc) * 1.12 || 1;
  const sx = W / Math.max(1, tot - 1), Y = v => H - (v - lo) / (hi - lo) * H, id = 'ac' + (++_gid), col = colImp(c);
  let d = ''; acc.forEach((v, i) => d += (i ? 'L' : 'M') + (i * sx).toFixed(1) + ' ' + Y(v).toFixed(1));
  const xa = (acc.length - 1) * sx;
  host.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%" height="${H}" preserveAspectRatio="none" role="img" aria-label="Diferencia acumulada"><defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${col}" stop-opacity=".05"/><stop offset="1" stop-color="${col}" stop-opacity=".35"/></linearGradient></defs><path d="${d}L${xa} ${Y(0)}L0 ${Y(0)}Z" fill="url(#${id})"/><line x1="0" x2="${W}" y1="${Y(0)}" y2="${Y(0)}" stroke="var(--ln2)"/><path class="g-linea" pathLength="1" d="${d}" fill="none" stroke="${col}" stroke-width="2.4"/>${proy ? `<path d="M${xa} ${Y(c)}L${W} ${Y(fin)}" fill="none" stroke="${col}" stroke-width="2" stroke-dasharray="5 5"/><circle cx="${xa}" cy="${Y(c)}" r="4.5" fill="${col}"/>` : ''}</svg>`;
  return { c, fin, proy };
}

/* Barras semanales de toda la red */
function barrasRed(host, o = {}) {
  const tope = Math.max(...D.sem.map(Math.abs));
  host.innerHTML = `<div class="barras">${D.sem.map((p, i) => {
    const op = o.foco == null ? (i >= D.sem.length - 4 ? 1 : .6) : (i === o.foco ? 1 : .3);
    return `<div class="bw" data-i="${i}"><div>${p > 0 ? `<b style="height:${(p / tope * 100).toFixed(0)}%;background:var(--sube);opacity:${op};animation-delay:${i * 16}ms"></b>` : ''}</div><div>${p < 0 ? `<b style="height:${(-p / tope * 100).toFixed(0)}%;background:var(--baja);opacity:${op};animation-delay:${i * 16}ms"></b>` : ''}</div></div>`;
  }).join('')}</div>`;
  host.onpointermove = ev => { const b = ev.target.closest('.bw'); if (!b) return tip.fuera(); const i = +b.dataset.i; tip.ver(`<b>Semana del ${fecha(D.semA[i])}</b><br>${eur(D.semR[i])} vendidos<br>${pct(D.sem[i])} frente a lo habitual`, ev.clientX, ev.clientY); };
  host.onpointerleave = () => tip.fuera();
}

/* ---------- semana a semana: datos para que cada estilo los dibuje como quiera */
const SEMANAS = () => D.sem.map((p, i) => ({ i, p, desde: D.semA[i], vendido: D.semR[i], ultima: i >= D.sem.length - 4 }));
const tipSemana = i => `<b>Semana del ${fecha(D.semA[i])}</b><br>${eur(D.semR[i])} vendidos<br>${pct(D.sem[i])} frente a lo habitual`;
function semanasBarras(host, H = 160, o = {}) {
  const W = Math.max(160, host.clientWidth || 300), izq = o.izq ?? 34, n = D.sem.length, top = [1, 2, 3, 4, 5, 8, 10, 15, 20, 30].find(t => t >= Math.max(...D.sem.map(Math.abs)) * 1.1) || 40;
  const Y = v => 8 + (top - v) / (2 * top) * (H - 26), bw = (W - izq) / n, ult = n - 4;
  let s = ''; [top, 0, -top].forEach(v => s += `<line x1="${izq}" x2="${W}" y1="${Y(v)}" y2="${Y(v)}" class="${v ? 'sb-rej' : 'sb-cero'}"/><text class="eje" x="${izq - 6}" y="${Y(v) + 4}" text-anchor="end">${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v)}${v ? ' %' : ''}</text>`);
  let mesAnt = -1; D.semA.forEach((d, i) => { const m = dt(d).getUTCMonth(); if (m !== mesAnt) { mesAnt = m; s += `<text class="eje" x="${izq + i * bw + 1}" y="${H}">${mes(d)}</text>`; } });
  D.sem.forEach((p, i) => { const y = p >= 0 ? Y(p) : Y(0), h = Math.max(1, Math.abs(Y(p) - Y(0))); s += `<rect class="bar ${p < 0 ? 'b-baja' : 'b-sube'}${i >= ult ? ' ult' : ''}" data-i="${i}" x="${(izq + i * bw + 1.5).toFixed(1)}" y="${y.toFixed(1)}" width="${Math.max(2, bw - 3).toFixed(1)}" height="${h.toFixed(1)}" rx="${o.rx ?? 2}" style="transform-origin:${p >= 0 ? 'bottom' : 'top'};animation-delay:${i * 14}ms"/>`; });
  if (o.ultimas !== false) s += `<rect x="${izq + ult * bw}" y="2" width="${(n - ult) * bw}" height="${H - 18}" class="sb-ult" rx="4"/><text class="eje" x="${W - 6}" y="16" text-anchor="end">últimas 4</text>`;
  host.innerHTML = `<div class="semanas"><svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="Ventas de toda la red por semana frente a lo habitual">${s}</svg></div>`;
  hoverBarras(host);
}
function hoverBarras(host) {
  host.onpointermove = ev => { let b = ev.target.closest('[data-i]');
    /* toda la columna de la semana responde, no solo la barra (en semanas tranquilas es diminuta) */
    if (!b) b = $$('[data-i]', host).find(x => { const r = x.getBoundingClientRect(); return ev.clientX >= r.left - 1.5 && ev.clientX <= r.right + 1.5; }); $$('[data-i]', host).forEach(x => x.classList.toggle('apagada', !!b && x !== b)); if (!b) return tip.fuera(); tip.ver(tipSemana(+b.dataset.i), ev.clientX, ev.clientY); };
  host.onpointerleave = () => { tip.fuera(); $$('[data-i]', host).forEach(x => x.classList.remove('apagada')); };
}

/* ---------- degradados y tramas compartidos (con colores del estilo) */
function defsSVG() {
  document.body.insertAdjacentHTML('afterbegin', `<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
    <linearGradient id="gradAnillo" x1="0" y1="0" x2="1" y2="1"><stop offset="0" style="stop-color:var(--ring1)"/><stop offset=".5" style="stop-color:var(--ring2)"/><stop offset="1" style="stop-color:var(--ring3)"/></linearGradient>
    <linearGradient id="gSube" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style="stop-color:var(--g-sube1)"/><stop offset="1" style="stop-color:var(--g-sube2)"/></linearGradient>
    <linearGradient id="gBaja" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style="stop-color:var(--g-baja1)"/><stop offset="1" style="stop-color:var(--g-baja2)"/></linearGradient>
    <pattern id="pPropios" width="5" height="5" patternUnits="userSpaceOnUse"><circle cx="2.5" cy="2.5" r="1.15" class="pt1"/></pattern>
    <pattern id="pOtros" width="5" height="5" patternUnits="userSpaceOnUse"><circle cx="2.5" cy="2.5" r=".95" class="pt2"/></pattern></defs></svg>`);
}
