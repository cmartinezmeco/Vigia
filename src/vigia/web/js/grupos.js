/* Patrones en varios locales (grupos.py), caídas o subidas: alertas parecidas en varios locales que, sumadas, pesan más que una grande en uno.
   Van en Hoy, por encima de las alertas sueltas. Los cuadrantes cruzan tamaño (euros por local) y extensión (locales).
   El texto habla de un patrón parecido y un posible origen común; nunca afirma que la causa sea la misma. */
const CUAD = { grande_muchos: 'Grande en muchos', pequeno_muchos: 'Pequeño en muchos', grande_uno: 'Grande en uno', pequeno_uno: 'Pequeño en uno' };
const claveDia = (rid, canal, f) => `${rid}-${sinTilde(canal)}-${String(f).replace(/-/g, '')}`;
const diasTxt = d => d === 1 ? 'desde hoy' : `${d} días`;

function pintarGrupos(x) {
  const h = $('#hoy-grupos'); if (!h) return;
  const gs = x.grupos || [];
  if (!gs.length) { h.innerHTML = ''; return; }
  const enGrupo = new Set(gs.flatMap(g => g.alertas));
  const filaDe = new Map(x.filas.map(f => [claveDia(f.rid, f.canal, x.fecha), f]));
  const sueltas = x.filas.filter(f => !enGrupo.has(claveDia(f.rid, f.canal, x.fecha)));
  const nLoc = gs.reduce((s, g) => s + g.locales, 0);
  h.innerHTML = `<section class="ventana v-grupos" aria-label="Patrones en varios locales"><div class="cab-v"><h2 class="h2">Patrones en varios locales</h2>
      <span class="sub">${gs.length === 1 ? 'Un patrón' : gs.length + ' patrones'} en ${nLoc} locales · desviaciones parecidas que conviene mirar juntas. Los euros están escalados por local: van con el número de locales y el % medio.</span></div>
    <div class="gr-cuerpo"><figure class="gr-cuad"><div class="c-graf gr-pant">${cuadrantes(gs, sueltas)}</div><figcaption>Cada círculo es una alerta o un patrón. A la izquierda, las alertas sueltas del día (gris); en la zona sombreada, los patrones en varios locales, más a la derecha cuantos más locales. Arriba, más euros por local; el tamaño son los euros en conjunto.</figcaption></figure>
      <div class="gr-lista">${gs.map((g, i) => tarjetaGrupo(g, i, filaDe, x.fecha)).join('')}</div></div></section>`;
  $$('[data-gr-ver]', h).forEach(b => b.onclick = () => {
    const ul = b.nextElementSibling, ab = ul.hidden; ul.hidden = !ab; b.setAttribute('aria-expanded', ab);
    b.textContent = ab ? 'Ocultar los locales' : b.dataset.txt;
  });
  $$('[data-gr-fila]', h).forEach(b => b.onclick = () => { const f = filaDe.get(b.dataset.grFila); if (f) abrirFila(f, b); });
  $$('[data-gr-punto]', h).forEach(c => {
    const i = +c.dataset.grPunto, g = gs[i];
    c.onpointerenter = ev => tip.ver(`<b>${esc(tituloGrupo(g))}</b><br>${eur(g.eur_conjunto, true)} en conjunto · ${pct(g.pct_medio)} de media<br>${CUAD[g.cuadrante]}`, ev.clientX, ev.clientY);
    c.onpointerleave = () => tip.fuera();
    c.onclick = () => { const t = $(`[data-g="${i}"]`, h); t?.scrollIntoView({ block: 'nearest', behavior: MOV ? 'smooth' : 'auto' }); t?.classList.add('resalta'); setTimeout(() => t?.classList.remove('resalta'), 1200); };
  });
  $$('[data-gr-suelta]', h).forEach(c => {
    const f = sueltas[+c.dataset.grSuelta];
    c.onpointerenter = ev => tip.ver(`<b>${esc((REST.get(f.rid) || {}).n || f.rid)} · ${esc(f.canal)}</b><br>${eur(f.eur, true)} · ${pct(f.pct)}<br>Alerta suelta`, ev.clientX, ev.clientY);
    c.onpointerleave = () => tip.fuera();
    c.onclick = () => abrirFila(f, c);
  });
}
const tituloGrupo = g => `${canalTxt(g.canal)} ${g.tipo === 'caida' ? 'cae' : 'sube'} en ${g.locales} locales ${g.ambito_texto}`;
function tarjetaGrupo(g, i, filaDe, dia) {
  const sube = g.tipo === 'subida', ver = `Ver los ${g.locales} locales`;
  const locs = g.restaurantes.map(rid => {
    const R = REST.get(rid), f = filaDe.get(claveDia(rid, g.canal, dia));
    return `<li>${f ? `<button type="button" class="gr-loc" data-gr-fila="${esc(claveDia(rid, g.canal, dia))}">` : '<span class="gr-loc">'}
      <b>${esc(R ? R.n : rid)}</b><small>${esc(R ? R.prov : SIN_UBI)}</small>
      ${f ? `<span class="num ${f.eur < 0 ? 'baja-tx' : 'sube-tx'}">${eur(f.eur, true)}</span><span class="num">${pct(f.pct)}</span>` : '<span class="gr-antes">días antes</span>'}
      ${f ? '</button>' : '</span>'}</li>`;
  }).join('');
  return `<article class="gr-t${sube ? ' sube' : ''}" data-g="${i}">
    <header><span class="gr-p-anillo" title="Puntos por tamaño y extensión">${anillo(Math.round(g.puntos), 48, 4)}</span>
      <div class="gr-cab"><span class="chip gr-q">${CUAD[g.cuadrante]}</span><h3>${esc(tituloGrupo(g))}</h3></div>
      <b class="num gr-eur ${sube ? 'sube-tx' : 'baja-tx'}">${eur(g.eur_conjunto, true)}<small>en conjunto</small></b></header>
    <p class="gr-cifras"><span><b class="num">${pct(g.pct_medio)}</b> de media por local</span><span><b class="num">${g.locales}</b> de ${g.comparables} comparables (${coma(g.parte_pct, 0)} %)</span><span>${g.motivo === 'gasto' ? (sube ? 'más' : 'menos') + ' gasto por cliente' : (sube ? 'más' : 'menos') + ' clientes'}</span><span>${diasTxt(g.dias)}${g.crece ? ' · <b class="gr-crece">va a más</b>' : ''}</span></p>
    <p class="gr-tx">Patrón parecido, posible origen común. ${esc(g.recomendacion)}</p>
    <p class="gr-azar">Por azar cabría esperar ${coma(g.esperados_por_azar, 1)} ${g.esperados_por_azar === 1 ? 'local' : 'locales'} así; hay ${g.locales}.</p>
    <button type="button" class="btn gr-ver" data-gr-ver data-txt="${ver}" aria-expanded="false">${ver}</button><ul class="gr-locs" hidden>${locs}</ul></article>`;
}
/* Tamaño (euros por local, escala log) frente a extensión: la columna izquierda es «un local» y la derecha, los grupos
   (escala log de locales). La línea horizontal es el umbral de «grande» de la configuración. */
function cuadrantes(gs, sueltas) {
  const W = 320, H = 230, iz = 8, ab = 30, ar = 8, de = 8, w = W - iz - de, umbral = D.grupos_umbral?.grande_eur_local ?? 1000;
  const ys = [umbral, ...gs.map(g => Math.abs(g.eur_conjunto) / g.locales), ...sueltas.map(f => Math.abs(f.eur))].filter(v => v > 0);
  const xMax = Math.max(12, ...gs.map(g => g.locales)) * 1.25, yMin = Math.min(...ys) / 1.8, yMax = Math.max(...ys) * 1.8;
  const xC = iz + .36 * w, X = v => v <= 1 ? iz + .18 * w : iz + w * (.44 + .5 * Math.log(v / 2) / Math.log(xMax / 2));
  const Y = v => ar + (1 - Math.log(v / yMin) / Math.log(yMax / yMin)) * (H - ar - ab), yC = Y(umbral);
  const rMax = Math.max(1, ...gs.map(g => Math.abs(g.eur_conjunto)), ...sueltas.map(f => Math.abs(f.eur))), R = v => 4 + 13 * Math.sqrt(Math.abs(v) / rMax);
  const pts = sueltas.map((f, i) => `<circle class="gr-s" data-gr-suelta="${i}" cx="${(X(1) + ((i * 37) % 25) - 12).toFixed(1)}" cy="${Y(Math.max(yMin, Math.abs(f.eur))).toFixed(1)}" r="${R(f.eur).toFixed(1)}" tabindex="0"><title>Alerta suelta</title></circle>`).join('')
    + gs.map((g, i) => `<circle class="gr-p ${g.tipo === 'subida' ? 'sube' : ''}" data-gr-punto="${i}" cx="${X(g.locales).toFixed(1)}" cy="${Y(Math.abs(g.eur_conjunto) / g.locales).toFixed(1)}" r="${R(g.eur_conjunto).toFixed(1)}" tabindex="0"><title>${esc(tituloGrupo(g))}</title></circle>`).join('');
  const base = H - ab;
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Alertas y patrones del día por tamaño y extensión">
    <rect class="gr-zona" x="${xC.toFixed(1)}" y="${ar}" width="${(W - de - xC).toFixed(1)}" height="${(base - ar).toFixed(1)}" rx="8"/>
    <line class="gr-eje" x1="${iz}" y1="${base}" x2="${W - de}" y2="${base}"/>
    <line class="gr-div" x1="${iz}" y1="${yC.toFixed(1)}" x2="${W - de}" y2="${yC.toFixed(1)}"/>
    <text class="gr-cl" x="${iz + 4}" y="${ar + 12}">Grande</text><text class="gr-cl" x="${xC + 6}" y="${ar + 12}">Grande</text>
    <text class="gr-cl" x="${iz + 4}" y="${base - 6}">Pequeño</text><text class="gr-cl" x="${xC + 6}" y="${base - 6}">Pequeño</text>
    <text class="gr-ax" x="${W - de - 6}" y="${(yC - 4).toFixed(1)}" text-anchor="end">${eur(umbral)} por local</text>
    <text class="gr-ax gr-col" x="${((iz + xC) / 2).toFixed(1)}" y="${base + 15}" text-anchor="middle">en un local</text>
    <text class="gr-ax gr-col" x="${((xC + W - de) / 2).toFixed(1)}" y="${base + 15}" text-anchor="middle">en varios locales →</text>
    ${pts}</svg>`;
}
