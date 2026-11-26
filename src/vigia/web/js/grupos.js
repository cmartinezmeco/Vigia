/* Patrones en varios locales (grupos.py), caídas o subidas. En Hoy, encima de las alertas sueltas: a la izquierda,
   una tarjeta corta por patrón (en cuántos locales y cuánto dinero en conjunto); a la derecha, el ranking de lo que
   más dinero mueve hoy, patrones y alertas sueltas juntos. Nunca se afirma que la causa sea la misma. */
const claveDia = (rid, canal, f) => `${rid}-${sinTilde(canal)}-${String(f).replace(/-/g, '')}`;
const RANK_N = 6;

function pintarGrupos(x) {
  const h = $('#hoy-grupos'); if (!h) return;
  const gs = x.grupos || [];
  if (!gs.length) { h.innerHTML = ''; return; }
  const filaDe = new Map(x.filas.map(f => [claveDia(f.rid, f.canal, x.fecha), f]));
  h.innerHTML = `<section class="ventana v-grupos" aria-label="Patrones en varios locales"><div class="cab-v"><h2 class="h2">Patrones en varios locales</h2>
      <span class="sub">Lo mismo en varios locales a la vez</span></div>
    <div class="gr-cuerpo"><div class="gr-lista">${gs.map((g, i) => tarjetaGrupo(g, i, filaDe, x.fecha)).join('')}</div>${rankingImpacto(gs, x)}</div></section>`;
  $$('[data-gr-ver]', h).forEach(b => b.onclick = () => verLocales(b));
  $$('[data-gr-fila]', h).forEach(b => b.onclick = () => { const f = filaDe.get(b.dataset.grFila); if (f) abrirFila(f, b); });
  $$('[data-rk-g]', h).forEach(b => b.onclick = () => {
    const t = $(`[data-g="${b.dataset.rkG}"]`, h), v = $('[data-gr-ver]', t);
    if (v && v.getAttribute('aria-expanded') !== 'true') verLocales(v);
    t.scrollIntoView({ block: 'nearest', behavior: MOV ? 'smooth' : 'auto' }); t.classList.add('resalta'); setTimeout(() => t.classList.remove('resalta'), 1200);
  });
  $$('[data-rk-f]', h).forEach(b => b.onclick = () => { const f = x.filas.find(y => y.id === b.dataset.rkF); if (f) abrirFila(f, b); });
}
function verLocales(b) {
  const det = b.nextElementSibling, ab = det.hidden; det.hidden = !ab; b.setAttribute('aria-expanded', ab);
  b.textContent = ab ? 'Ocultar' : b.dataset.txt;
}
function tarjetaGrupo(g, i, filaDe, dia) {
  const sube = g.tipo === 'subida', ver = `Ver los ${g.locales} locales`, lugar = g.ambito_texto.replace(/^de /, '');
  const media = dec(Math.abs(g.pct_medio), 0) + (IDI === 'en' ? '%' : ' %');
  const locales = g.por_local || g.restaurantes.map(rid => ({ restaurante_id: rid, eur: null, dias: 1 }));
  const locs = locales.map(l => {
    const R = REST.get(l.restaurante_id), k = claveDia(l.restaurante_id, g.canal, dia), f = filaDe.get(k);
    return `<li>${f ? `<button type="button" class="gr-loc" data-gr-fila="${esc(k)}">` : '<span class="gr-loc">'}
      <b>${esc(R ? R.n : l.restaurante_id)}</b><span class="gr-loc-d">${l.eur != null ? `<span class="num ${l.eur < 0 ? 'baja-tx' : 'sube-tx'}">${eur(l.eur, true)}</span>` : ''}${l.dias > 1 ? `<small>${l.dias} días</small>` : ''}</span>
      ${f ? '</button>' : '</span>'}</li>`;
  }).join('');
  return `<article class="gr-t${sube ? ' sube' : ''}" data-g="${i}">
    <span class="chip gr-q">${esc(canalTxt(g.canal))} · ${esc(lugar)}</span>
    <div class="gr-cifra"><span><b class="num">${g.locales}</b> locales</span><span class="gr-flecha">→</span><span><b class="num ${sube ? 'sube-tx' : 'baja-tx'}">${eur(g.eur_conjunto, true)}</b> ${g.dias > 1 ? 'acumulados' : 'del día'}</span></div>
    <p class="gr-linea">${sube ? 'Suben' : 'Caen'} un ${media} de media · ${g.dias === 1 ? 'hoy' : g.dias + ' días'}${g.crece ? ' · va a más' : ''}</p>
    <button type="button" class="btn gr-ver" data-gr-ver data-txt="${ver}" aria-expanded="false">${ver}</button>
    <div class="gr-det" hidden><ul class="gr-locs">${locs}</ul><p class="gr-tx">${esc(g.recomendacion)}</p></div></article>`;
}
/* Lo que más dinero mueve hoy: patrones (en conjunto) y alertas sueltas, en barras del mismo eje */
function rankingImpacto(gs, x) {
  const en = new Set(gs.flatMap(g => g.alertas));
  const items = [...gs.map((g, i) => ({ g: true, i, eur: g.eur_conjunto, n: `${canalTxt(g.canal)} · ${g.ambito_texto.replace(/^de /, '')}`, s: `${g.locales} locales · ${g.dias > 1 ? `${g.dias} días acumulados` : 'del día'}` })),
    ...x.filas.filter(f => !en.has(claveDia(f.rid, f.canal, x.fecha))).map(f => ({ g: false, id: f.id, eur: f.eur, n: `${(REST.get(f.rid) || {}).n?.split(' · ')[0] || f.rid} · ${f.canal}`, s: `1 local · ${periodoImpactoFila(f).toLowerCase()}` }))]
    .sort((a, b) => Math.abs(b.eur) - Math.abs(a.eur)).slice(0, RANK_N);
  const max = Math.max(1, ...items.map(it => Math.abs(it.eur)));
  return `<aside class="gr-rank" aria-label="Mayor impacto en ventas"><div class="c-graf gr-pant">
      <p class="gr-rk-tit">Mayor impacto en ventas</p>
      <ol>${items.map((it, k) => `<li><button type="button" class="gr-rk${it.g ? ' es-g' : ''}" ${it.g ? `data-rk-g="${it.i}"` : `data-rk-f="${esc(it.id)}"`}>
        <span class="gr-rk-n"><b>${k + 1}</b>${esc(it.n)}<small>${esc(it.s)}</small></span>
        <span class="gr-rk-b"><i class="${it.eur < 0 ? 'cae' : 'sube'}" style="width:${(100 * Math.abs(it.eur) / max).toFixed(1)}%"></i></span>
        <span class="num gr-rk-e ${it.eur < 0 ? 'baja-tx' : 'sube-tx'}">${eurK(it.eur)}</span></button></li>`).join('')}</ol>
      <p class="gr-rk-ley"><span class="es-g">■</span> patrón en varios locales <span>■</span> alerta de un local</p></div></aside>`;
}
