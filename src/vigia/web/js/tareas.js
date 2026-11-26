/* Tareas: estado, planes aceptados y tablero. */
const ESTADOS_T = [['pend', 'Pendiente'], ['curso', 'En curso'], ['hecho', 'Hecho']];
function nuevaTarea(a, txt, estado = 'pend') {
  const t = { id: 't' + Date.now() + Math.random().toString(36).slice(2, 5), alerta: a.alerta_id, txt, estado, quien: 'Zona ' + a.zona, cuando: fecha(DIA.fecha ? idxF(DIA.fecha) : D.hoy) };
  E.tareas.push(t); return t;
}
/* Una alerta con su plan ya en la bandeja (aceptado o asignado): no se vuelve a meter */
const planEnBandeja = a => E.hechas.has(a.alerta_id) || E.tareas.some(t => t.alerta === a.alerta_id);
function progresoTareas() { const n = E.tareas.length, h = E.tareas.filter(t => t.estado === 'hecho').length; return { n, h }; }

/* ---------- plan y tareas */
function aceptarPlan(a) {
  if (planEnBandeja(a)) return aviso('Este plan ya está en tu bandeja de tareas.');
  planIA(a).forEach((p, k) => nuevaTarea(a, p.t, k === 0 ? 'hecho' : 'pend')); E.hechas.add(a.alerta_id); sonido();
  aviso('Plan aceptado: 3 tareas en tu bandeja', () => { E.hechas.delete(a.alerta_id); E.tareas = E.tareas.filter(t => t.alerta !== a.alerta_id); K.alCambiar('plan'); });
  K.alCambiar('plan');
}
function avanzarTarea(id, estado) {
  const t = E.tareas.find(x => x.id === id); if (!t) return; t.estado = estado; sonido('ok'); const p = progresoTareas();
  if (estado === 'hecho') { aviso(`Hecha · ${p.h} de ${p.n}`); if (p.h === p.n) { confeti(coloresConfeti()); sonido('fin'); aviso('¡Bandeja al día!', null, 'chispa'); } }
  K.alCambiar('tarea');
}
const tareasDe = estado => E.tareas.filter(t => t.estado === estado);

function anillosTareas(tam = 200) {
  const { n, h } = progresoTareas(), cu = tareasDe('curso').length, pe = tareasDe('pend').length;
  const ring = (r, v, col, k) => { const c = 2 * Math.PI * r; return `<circle class="pista" r="${r}"/><circle class="a" r="${r}" stroke="${col}" stroke-dasharray="${c.toFixed(1)}" stroke-dashoffset="${c.toFixed(1)}" data-off="${(c * (1 - (n ? v / n : 0))).toFixed(1)}" transform="rotate(-90)" style="transition-delay:${k * 120}ms"/>`; };
  return `<svg class="anillos3" width="${tam}" height="${tam}" viewBox="-110 -110 220 220" role="img" aria-label="${h} de ${n} tareas hechas, ${cu} en curso, ${pe} pendientes">${ring(94, h, 'var(--ok-tx)', 0)}${ring(74, cu, 'var(--ac)', 1)}${ring(54, pe, 'var(--tx3)', 2)}<text class="c1" y="9">${n ? `${h}/${n}` : '0'}</text><text class="c2" y="30">${n ? 'hechas' : 'tareas'}</text></svg>`;
}
const animarAnillos = root => requestAnimationFrame(() => setTimeout(() => $$('.anillos3 .a', root).forEach(a => a.style.strokeDashoffset = a.dataset.off), 60));
const leyTareas = () => `<div class="ley3"><span><i style="background:var(--ok-tx)"></i>Hechas · ${tareasDe('hecho').length}</span><span><i style="background:var(--ac)"></i>En curso · ${tareasDe('curso').length}</span><span><i style="background:var(--tx3)"></i>Pendientes · ${tareasDe('pend').length}</span></div>`;

/* ---------- Tareas */
let MOVIDA = null;   /* la tarea que acaba de cambiar de columna: es la única que se anima al repintar */
function vTareas(m) {
  const { n, h } = progresoTareas(), quieto = !m.classList.contains('vista-entra');
  m.innerHTML = `<header class="cab-vista"><div><h1 class="titulo">Tareas</h1><p class="sub">Lo que sale de los planes aceptados. Pulsa para avanzar cada tarea.</p></div>
      <div class="prog-c ventana">${anillosTareas(120)}<div>${leyTareas()}<p class="sub">${n ? (h === n ? '¡Todo hecho!' : `${n - h} por hacer`) : 'Sin tareas todavía'}</p></div></div></header>
    <div class="kanban${quieto ? ' quieto' : ''}">${ESTADOS_T.map(([k, nombre]) => `<section class="ventana col" data-col="${k}"><h3>${nombre}<span class="bola">${tareasDe(k).length}</span></h3>
      ${tareasDe(k).map((t, i) => `<div class="tk${t.id === MOVIDA ? ' llega' : ''}" data-t="${t.id}" style="animation-delay:${i * 40}ms"><b>${esc(t.txt)}</b><small>${esc(POR_ID.get(t.alerta)?.restaurante || '')} · ${esc(t.quien)}</small>
        <div class="acc">${k !== 'hecho' ? `<button type="button" class="chip-b" data-mover="${k === 'pend' ? 'curso' : 'hecho'}">${k === 'pend' ? 'Empezar' : ic('ok', 13, 3) + ' Hecha'}</button>` : `<span class="chip ok">${ic('ok', 12, 3)} Hecha</span>`}<button type="button" class="chip-b" data-id="${t.alerta}">Ver alerta</button></div></div>`).join('') || `<p class="vacio">${k === 'pend' ? 'Acepta el plan de una alerta y sus pasos llegarán aquí.' : 'Nada por aquí.'}</p>`}</section>`).join('')}</div>`;
  MOVIDA = null; animarAnillos(m);
  $$('[data-mover]', m).forEach(b => b.onclick = () => { const el = b.closest('.tk'); el.classList.add('sale'); MOVIDA = el.dataset.t; setTimeout(() => avanzarTarea(el.dataset.t, b.dataset.mover), MOV ? 360 : 0); });
  $$('.tk [data-id]', m).forEach(b => b.onclick = () => abrirAlerta(b.dataset.id, b.closest('.tk')));
}
