"""Oculta las cifras de la app en las capturas y GIF del README cuando se graban con datos reales de RBE.

Los datos del reto no se suben al repositorio, así que las imágenes tampoco pueden enseñarlos. Antes de grabar se
inyecta en la página un script que cambia cada dígito por «•»: ventas, tickets, porcentajes, recuentos y códigos de
restaurante. Se dejan las fechas, los ceros sueltos («0 tareas») y las velocidades del rebobinado («×2»): no dicen
nada de las ventas y hacen que el texto se lea bien.
Con datos sintéticos no se oculta nada.
"""
from __future__ import annotations

from pathlib import Path

MESES = ("enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre|"
         "ene|feb|mar|abr|may|jun|jul|ago|sep|oct|nov|dic|"
         "January|February|March|April|May|June|July|August|September|October|November|December|"
         "Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec")

# Se respetan «30 de septiembre de 2026», «30 sep», «Sep 30, 2026» y los años sueltos; el resto de dígitos, «•».
SCRIPT = r"""
(() => {
  const fecha = /(\d{1,2}(?: de)? (?:MESES)\b(?:,? (?:de )?\d{4})?)|((?:MESES)\.? \d{1,2}\b(?:, \d{4})?)|(\b20[2-3]\d\b)|((?<![\d.,])0(?![\d.,])|×\d)|\d/g;
  const tapar = s => s.replace(fecha, (m, a, b, c, d) => (a || b || c || d) ? m : '•');
  const repasar = raiz => {
    const w = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT);
    for (let n = w.nextNode(); n; n = w.nextNode()) {
      const v = n.nodeValue;
      if (/\d/.test(v)) { const t = tapar(v); if (t !== v) n.nodeValue = t; }
    }
  };
  const vigilar = () => {
    repasar(document.body);
    new MutationObserver(ms => {
      for (const m of ms) {
        if (m.type === 'characterData') { const v = m.target.nodeValue, t = tapar(v); if (t !== v) m.target.nodeValue = t; }
        else m.addedNodes.forEach(n => n.nodeType === 3 ? (n.nodeValue = tapar(n.nodeValue)) : n.nodeType === 1 && repasar(n));
      }
    }).observe(document.body, {childList: true, subtree: true, characterData: true});
  };
  document.readyState === 'loading' ? addEventListener('DOMContentLoaded', vigilar) : vigilar();
})();
""".replace("MESES", MESES)


def hace_falta(app: Path) -> bool:
    """True si la app se generó con datos reales (no sintéticos)."""
    return '"sinteticos":true' not in app.read_text(encoding="utf-8")
