/* Logo del catalejo y fondo Retrofuturo. */
/* ---------- logo: el catalejo en 3D (prototipos/logo/catalejo-clasico.html)
   Tramos cilíndricos y cónicos vistos en perspectiva, así que gira de verdad sin aplastarse. Se pinta en función
   del tiempo: LOGO.pintar(svg, t). En reposo (t = 0) es el logo fijo del riel y del favicon; al abrir la app corre
   una vez: gira hacia nosotros, nos acercamos al ocular y su aro se convierte en el visor con la línea de ventas. */
const LOGO = (() => {
  const W = 40, C = 20, D = 45, S = 1.95, L = 14.6, R_VISOR = 11.5, N = 56, BL = '#fff', TR = 1.5, FIN = 7.2;
  const TRAMOS = [
    { k: 'ocular', x0: 0, x1: 2.3, r0: .95, r1: .95 },
    { k: 'tubo1', x0: 2.3, x1: 7.4, r0: 1.45, r1: 1.45, juntas: [4.9] },
    { k: 'anillo', x0: 7.4, x1: 8.3, r0: 1.95, r1: 1.95, macizo: true },
    { k: 'tubo2', x0: 8.3, x1: L, r0: 2.1, r1: 2.85, juntas: [11.3], lente: true }];
  const sum = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]], res = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
  const mul = (a, k) => [a[0] * k, a[1] * k, a[2] * k], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const cruz = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const norm = a => mul(a, 1 / Math.hypot(...a));
  const lerp = (a, b, t) => a + (b - a) * t, lerpV = (a, b, t) => a.map((v, i) => lerp(v, b[i], t));
  const slerp = (a, b, t) => { const om = Math.acos(Math.min(1, Math.max(-1, dot(a, b)))); if (om < 1e-4) return lerpV(a, b, t); const s = Math.sin(om); return sum(mul(a, Math.sin((1 - t) * om) / s), mul(b, Math.sin(t * om) / s)); };
  const tramo = (t, a, b) => Math.min(1, Math.max(0, (t - a) / (b - a)));
  const suave = x => x * x * (3 - 2 * x), io3 = x => x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2, sale = x => 1 - Math.pow(1 - x, 3);
  const CAM = [0, 0, D], proy = p => { const k = D / (D - p[2]); return [C + S * p[0] * k, C + S * p[1] * k]; };
  const base = d => { const u = norm(cruz(d, Math.abs(d[2]) > .9 ? [0, 1, 0] : [0, 0, 1])); return [u, cruz(d, u)]; };
  const circulo = (c, r, u, v) => Array.from({ length: N }, (_, i) => { const a = i / N * 2 * Math.PI; return sum(c, sum(mul(u, r * Math.cos(a)), mul(v, r * Math.sin(a)))); });
  function envolvente(pts) {
    pts = pts.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    const x = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]), inf = [], sup = [];
    for (const p of pts) { while (inf.length > 1 && x(inf[inf.length - 2], inf[inf.length - 1], p) <= 0) inf.pop(); inf.push(p); }
    for (const p of pts.slice().reverse()) { while (sup.length > 1 && x(sup[sup.length - 2], sup[sup.length - 1], p) <= 0) sup.pop(); sup.push(p); }
    return inf.slice(0, -1).concat(sup.slice(0, -1));
  }
  const ruta = (pts, cerrar = true) => pts.length ? 'M' + pts.map(p => p[0].toFixed(2) + ' ' + p[1].toFixed(2)).join('L') + (cerrar ? 'Z' : '') : '';
  const mira = (p, n) => dot(n, res(CAM, p)) > 0;
  const rd = g => g * Math.PI / 180;
  const D0 = norm([Math.cos(rd(-34)) * .93, Math.sin(rd(-34)) * .93, .37]), D1 = [0, 0, -1];
  const CENTRO0 = [-.35, .55, 0], CENTRO1 = [0, 0, -L / 2], Z_FINAL = D - D * .95 * S / R_VISOR, Z_GIRO = 26;
  const SERIE = 'M5.6 14.6l2.4-1 2 .9 2-5.6 2 4.2 2-1.1 2.4.9';
  const estrella = (x, y, r) => `<path fill="${BL}" d="M${x} ${y - r}l${r * .32} ${r * .68} ${r * .68} ${r * .32}-${r * .68} ${r * .32}-${r * .32} ${r * .68}-${r * .32}-${r * .68}-${r * .68}-${r * .32} ${r * .68}-${r * .32}z"/>`;
  let n = 0;
  function nuevo(radio = 0) {
    const uid = 'lg' + (n++), s = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    s.setAttribute('viewBox', `0 0 ${W} ${W}`); s.setAttribute('aria-hidden', 'true'); s.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
    s.dataset.uid = uid;
    s.innerHTML = `<defs><linearGradient id="f${uid}" gradientUnits="userSpaceOnUse" x1="2" y1="6" x2="38" y2="34"><stop offset="0" stop-color="#F2A81D"/><stop offset=".38" stop-color="#EE7A2A"/><stop offset=".72" stop-color="#E2561B"/><stop offset="1" stop-color="#C62E1F"/></linearGradient>
      <radialGradient id="cr${uid}" cx=".35" cy=".35" r=".8"><stop offset="0" stop-color="#fff" stop-opacity=".55"/><stop offset=".6" stop-color="#FFD9A8" stop-opacity=".35"/><stop offset="1" stop-color="#C9461A" stop-opacity=".55"/></radialGradient>
      <clipPath id="v${uid}" class="lg-recorte"></clipPath></defs><rect width="${W}" height="${W}" rx="${radio}" fill="url(#f${uid})"/><g class="lg-cuadro"></g>`;
    return s;
  }
  function pintar(svg, t) {
    const uid = svg.dataset.uid, fondo = `url(#f${uid})`;
    const g = io3(tramo(t, .8, 3.3)), a = io3(tramo(t, 3.2, 4.8));
    const d = norm(slerp(D0, D1, g)), E = sum(sum(lerpV(CENTRO0, CENTRO1, g), mul(d, -L / 2)), [0, 0, Z_GIRO * g + (Z_FINAL - Z_GIRO) * a]);
    const [u, v] = base(d), otros = 1 - suave(tramo(t, 3.9, 4.6));
    const piezas = TRAMOS.map(s => { const c0 = sum(E, mul(d, s.x0)), c1 = sum(E, mul(d, s.x1)); return { s, c0, c1, k0: circulo(c0, s.r0, u, v), k1: circulo(c1, s.r1, u, v), z: (c0[2] + c1[2]) / 2 }; }).sort((p, q) => p.z - q.z);
    const capas = []; let ojo = null;
    for (const { s, c0, c1, k0, k1 } of piezas) {
      const esOcular = s.k === 'ocular';
      let h = `<path d="${ruta(envolvente(k0.concat(k1).map(proy)))}" fill="${s.macizo ? BL : fondo}" stroke="${BL}" stroke-width="${TR}" stroke-linejoin="round"/>`;
      (s.juntas || []).forEach(x => {
        const c = sum(E, mul(d, x)), r = lerp(s.r0, s.r1, (x - s.x0) / (s.x1 - s.x0)), arcos = []; let arco = [];
        for (let i = 0; i <= N; i++) { const an = i / N * 2 * Math.PI, w = sum(mul(u, Math.cos(an)), mul(v, Math.sin(an))), q = sum(c, mul(w, r)); if (dot(w, res(CAM, q)) > 0) arco.push(proy(q)); else if (arco.length) { arcos.push(arco); arco = []; } }
        if (arco.length) arcos.push(arco);
        arcos.forEach(ar => h += `<path d="${ruta(ar, false)}" fill="none" stroke="${BL}" stroke-width="${TR * .7}" stroke-linecap="round" opacity=".6"/>`);
      });
      if (!esOcular && mira(c1, d)) {
        h += `<path d="${ruta(k1.map(proy))}" fill="${s.lente ? `url(#cr${uid})` : fondo}" stroke="${BL}" stroke-width="${TR}"/>`;
        if (s.lente) { const q = proy(sum(c1, sum(mul(u, -.42 * s.r1), mul(v, -.42 * s.r1)))); h += `<circle cx="${q[0].toFixed(2)}" cy="${q[1].toFixed(2)}" r=".55" fill="${BL}" opacity=".9"/>`; }
      }
      if (!esOcular && mira(c0, mul(d, -1))) h += `<path d="${ruta(k0.map(proy))}" fill="${fondo}" stroke="${BL}" stroke-width="${TR}"/>`;
      if (esOcular && mira(c0, mul(d, -1))) ojo = { pts: k0.map(proy), c: proy(c0) };
      capas.push(`<g opacity="${(esOcular ? 1 : otros).toFixed(3)}">${h}</g>`);
    }
    let visor = '';
    if (ojo) {
      capas.push(`<path d="${ruta(ojo.pts)}" fill="${fondo}" stroke="${BL}" stroke-width="${lerp(TR, 2.2 * R_VISOR / 8.8, suave(tramo(t, 3.6, 4.8))).toFixed(2)}"/>`);
      const vis = suave(tramo(t, 4.35, 4.8));
      if (vis > 0) {
        const k = Math.max(...ojo.pts.map(q => Math.hypot(q[0] - ojo.c[0], q[1] - ojo.c[1]))) / 8.8, linea = 1 - suave(tramo(t, 4.8, 5.9));
        const ePico = t < 5.85 ? 0 : t < 6.05 ? lerp(.3, 1.5, sale(tramo(t, 5.85, 6.05))) : lerp(1.5, 1, suave(tramo(t, 6.05, 6.35)));
        const aro = tramo(t, 6.05, 7), oAro = t < 6.05 ? 0 : aro < .15 ? aro / .15 * .9 : .9 * (1 - (aro - .15) / .85);
        svg.querySelector('.lg-recorte').innerHTML = `<path d="${ruta(ojo.pts)}"/>`;
        visor = `<g clip-path="url(#v${uid})" opacity="${vis.toFixed(3)}"><g transform="translate(${ojo.c[0].toFixed(2)} ${ojo.c[1].toFixed(2)}) scale(${k.toFixed(4)}) translate(-12 -12)" fill="none" stroke="${BL}" stroke-linecap="round" stroke-linejoin="round">
          <circle cx="12" cy="12" r="7.2" stroke-width=".9" opacity=".35"/><path stroke-width="1.4" d="M12 3.2v1.7M12 19.1v1.7M3.2 12h1.7M19.1 12h1.7"/>
          <path d="${SERIE}" pathLength="1" stroke-dasharray="1" stroke-dashoffset="${linea.toFixed(3)}" stroke-width="1.7"/>
          ${ePico ? `<circle cx="12" cy="8.9" r="${(1.15 * ePico).toFixed(3)}" fill="${BL}" stroke="none"/>` : ''}
          ${oAro > 0 ? `<circle cx="12" cy="8.9" r="${(2 * lerp(.5, 1.9, sale(aro))).toFixed(3)}" stroke-width="1.1" opacity="${oAro.toFixed(3)}"/>` : ''}</g></g>`;
      }
    }
    const est = 1 - suave(tramo(t, .8, 1.3));
    svg.querySelector('.lg-cuadro').innerHTML = capas.join('') + visor + (est > 0 ? `<g opacity="${est.toFixed(3)}">${estrella(33.4, 6.6, 2.6)}</g>` : '');
    return svg;
  }
  /* el logo fijo: se calcula una vez y se reutiliza */
  let fijoHTML = null;
  const fijo = () => { if (!fijoHTML) fijoHTML = pintar(nuevo(), 0).innerHTML; const s = nuevo(); s.innerHTML = fijoHTML.replaceAll(/lg\d+/g, s.dataset.uid); return s; };
  /* favicon: el mismo logo, con las esquinas redondeadas */
  function favicon() {
    const s = pintar(nuevo(12), 0), l = document.createElement('link');
    l.rel = 'icon'; l.type = 'image/svg+xml'; l.href = 'data:image/svg+xml,' + encodeURIComponent(new XMLSerializer().serializeToString(s));
    document.head.appendChild(l);
  }
  return { nuevo, pintar, fijo, favicon, FIN };
})();

/* ---------- fondo «Retrofuturo»: la línea temporal en tres cintas que cruzan la pantalla en una S, con luces que
   las recorren. Una hebra roja se separa de la cinta central, cae y vuelve a unirse (una anomalía que se recupera).
   Alrededor, formas de cartel de los 70: un cuarto de círculo a franjas, un medio sol que asoma y estrellas.
   Se pinta una vez; solo se animan transform, opacity y el avance de las luces por su trazado. */
function fondoRetro() {
  const bez = (p, t) => { const u = 1 - t; return [0, 1].map(k => u * u * u * p[0][k] + 3 * u * u * t * p[1][k] + 3 * u * t * t * p[2][k] + t * t * t * p[3][k]); };
  const P = [[-80, 760], [330, 760], [520, 360], [900, 360]], Q = [[900, 360], [1220, 360], [1300, 560], [1540, 470]];
  const f = t => t < .5 ? bez(P, t * 2) : bez(Q, t * 2 - 1);   /* dos tramos con la misma tangente en la cresta: sin quiebro */
  const nor = t => { const a = f(Math.max(0, t - 1e-3)), b = f(Math.min(1, t + 1e-3)), dx = b[0] - a[0], dy = b[1] - a[1], n = Math.hypot(dx, dy) || 1; return [-dy / n, dx / n]; };
  const linea = (off, n, t0 = 0, t1 = 1) => { let d = ''; for (let i = 0; i <= n; i++) { const t = t0 + (t1 - t0) * i / n, [x, y] = f(t), [nx, ny] = nor(t), o = off(t); d += (i ? 'L' : 'M') + (x + nx * o).toFixed(1) + ' ' + (y + ny * o).toFixed(1); } return d; };
  const SEP = 32, cintas = [0, 1, 2].map(i => linea(() => (i - 1) * SEP, 160));
  const tramo = linea(t => 130 * Math.exp(-(((t - .74) / .07) ** 2)), 90, .6, .88);
  const est = 'M0 -9L2.3 -2.3 9 0 2.3 2.3 0 9-2.3 2.3-9 0-2.3-2.3Z';
  return `<div class="retro-fondo"><svg viewBox="0 0 1440 900" preserveAspectRatio="xMidYMid slice">
    ${[[40, 3], [62, 2], [84, 1]].map(([r, b]) => `<circle cx="0" cy="0" r="${r}" fill="none" stroke="var(--banda${b})" stroke-width="13"/>`).join('')}
    <circle class="rf-orbita" r="3.5" style="offset-path:path('M62 0 A62 62 0 0 1 0 62')"/>
    <g class="rf-medio"><circle cx="1320" cy="905" r="250" fill="none" stroke="var(--ln2)" stroke-width="2"/>${[[200, 1], [150, 2], [100, 3]].map(([r, b]) => `<circle cx="1320" cy="905" r="${r}" fill="var(--banda${b})"/>`).join('')}</g>
    ${[[1180, 150], [1290, 230], [620, 610], [300, 250], [960, 690]].map(([x, y], k) => `<path class="rf-est" style="animation-delay:${-k * 1.3}s" transform="translate(${x} ${y})" fill="var(--banda3)" d="${est}"/>`).join('')}
    <path class="rf-rama" d="${tramo}" fill="none" stroke="var(--rama)" stroke-width="9" stroke-linecap="round" pathLength="1"/>
    ${cintas.map((d, i) => `<path d="${d}" fill="none" stroke="var(--banda${i + 1})" stroke-width="26" stroke-linecap="round"/>`).join('')}
    ${cintas.map((d, i) => [0, 1].map(j => `<circle class="rf-luz" r="${6 - i}" style="offset-path:path('${d}');animation-delay:${(-i * 3.1 - j * 4.6).toFixed(1)}s"/>`).join('')).join('')}
    <circle class="rf-roja" r="7" style="offset-path:path('${tramo}')"/></svg></div>`;
}
