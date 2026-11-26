/* Patrones en varios locales (grupos.py), caídas o subidas. En Hoy, encima de las alertas sueltas, una tarjeta corta
   por patrón: en cuántos locales y cuánto dinero en conjunto. Al desplegarla, sus locales y qué conviene revisar.
   Nunca se afirma que la causa sea la misma. */
const claveDia = (rid, canal, f) => `${rid}-${sinTilde(canal)}-${String(f).replace(/-/g, '')}`;

function pintarGrupos(x) {
  const h = $('#hoy-grupos'); if (!h) return;
  const gs = x.grupos || [];
  if (!gs.length) { h.innerHTML = ''; return; }
  const filaDe = new Map(x.filas.map(f => [claveDia(f.rid, f.canal, x.fecha), f]));
  h.innerHTML = `<section class="ventana v-grupos" aria-label="Patrones en varios locales"><div class="cab-v"><h2 class="h2">Patrones en varios locales</h2>
      <span class="sub">Lo mismo en varios locales a la vez</span></div>
    <div class="gr-lista">${gs.map((g, i) => tarjetaGrupo(g, i, filaDe, x.fecha)).join('')}</div></section>`;
  $$('[data-gr-ver]', h).forEach(b => b.onclick = () => {
    const det = b.nextElementSibling, ab = det.hidden; det.hidden = !ab; b.setAttribute('aria-expanded', ab);
    b.textContent = ab ? 'Ocultar' : b.dataset.txt;
  });
  $$('[data-gr-fila]', h).forEach(b => b.onclick = () => { const f = filaDe.get(b.dataset.grFila); if (f) abrirFila(f, b); });
}
function tarjetaGrupo(g, i, filaDe, dia) {
  const sube = g.tipo === 'subida', ver = `Ver los ${g.locales} locales`, lugar = g.ambito_texto.replace(/^de /, '');
  const media = dec(Math.abs(g.pct_medio), 0) + (IDI === 'en' ? '%' : ' %');
  const locs = g.restaurantes.map(rid => {
    const R = REST.get(rid), f = filaDe.get(claveDia(rid, g.canal, dia));
    return `<li>${f ? `<button type="button" class="gr-loc" data-gr-fila="${esc(claveDia(rid, g.canal, dia))}">` : '<span class="gr-loc">'}
      <b>${esc(R ? R.n : rid)}</b>${f ? `<span class="num ${f.eur < 0 ? 'baja-tx' : 'sube-tx'}">${eur(f.eur, true)}</span>` : '<span class="gr-antes">días antes</span>'}
      ${f ? '</button>' : '</span>'}</li>`;
  }).join('');
  return `<article class="gr-t${sube ? ' sube' : ''}" data-g="${i}">
    <span class="chip gr-q">${esc(canalTxt(g.canal))} · ${esc(lugar)}</span>
    <div class="gr-cifra"><span><b class="num">${g.locales}</b> locales</span><span class="gr-flecha">→</span><span><b class="num ${sube ? 'sube-tx' : 'baja-tx'}">${eur(g.eur_conjunto, true)}</b> en conjunto</span></div>
    <p class="gr-linea">${sube ? 'Suben' : 'Caen'} un ${media} de media · ${g.dias === 1 ? 'hoy' : g.dias + ' días'}${g.crece ? ' · va a más' : ''}</p>
    <button type="button" class="btn gr-ver" data-gr-ver data-txt="${ver}" aria-expanded="false">${ver}</button>
    <div class="gr-det" hidden><ul class="gr-locs">${locs}</ul><p class="gr-tx">${esc(g.recomendacion)}</p></div></article>`;
}
