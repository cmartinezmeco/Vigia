"""Genera las ilustraciones animadas del README (docs/media/*.svg) con el estilo Cristal de la app.

    python scripts/medios_readme.py

- Paisaje lavanda al atardecer, ventanas de cristal, acento violeta #5B3BFF y tipografía Funnel.
- La animación va solo en CSS dentro del SVG (sin JavaScript), así GitHub la muestra dentro de <img>.
- Las fuentes Funnel Display y Funnel Sans (OFL) van incrustadas, recortadas a los caracteres que usa cada SVG.
- Con «reducir movimiento» activado en el sistema, las ilustraciones se quedan quietas en su estado final.
- Las cifras de la prioridad salen de config/default.yaml y de la fórmula de src/vigia/prioritize.py.
"""
from __future__ import annotations

import base64
import io
import math
import re
from html import escape, unescape
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

RAIZ = Path(__file__).resolve().parents[1]
WEB = RAIZ / "src" / "vigia" / "web"
SALIDA = RAIZ / "docs" / "media"

# Colores de Cristal (modo claro), los mismos que src/vigia/web/app.css
TX, TX2, TX3 = "#100C2E", "#4E5173", "#5C5F80"
AC, BAJA, SUBE = "#5B3BFF", "#E11D48", "#2F5FE8"
PISTA = "rgba(70,60,140,.12)"


# ------------------------------------------------------------------ utilidades
def t(x: float, y: float, texto: str, cls: str = "s", size: float = 14, color: str = TX, anchor: str = "start",
      peso: int | None = None, extra: str = "") -> str:
    w = f' font-weight="{peso}"' if peso else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" font-size="{size}" fill="{color}" '
            f'text-anchor="{anchor}"{w} {extra}>{escape(texto)}</text>')


def lineas(x: float, y: float, filas: list[str], paso: float = 20, **kw) -> str:
    return "".join(t(x, y + i * paso, f, **kw) for i, f in enumerate(filas))


_METRICA: dict[str, TTFont] = {}


def ancho(texto: str, size: float, fuente: str = "funnel-sans.woff2", peso: int = 400) -> float:
    """Ancho aproximado del texto con las métricas de la fuente (instancia por defecto, algo más si es negrita)."""
    if fuente not in _METRICA:
        _METRICA[fuente] = TTFont(WEB / fuente)
    f = _METRICA[fuente]
    cmap, hmtx, upm = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm
    total = sum(hmtx[cmap.get(ord(c), ".notdef")][0] for c in texto)
    return total / upm * size * (1 + max(0, peso - 400) / 400 * 0.08)


def pastilla(x: float, y: float, texto: str, size: float = 13, fondo: str = "rgba(255,255,255,.72)",
             color: str = TX2, peso: int = 600, borde: str = "rgba(255,255,255,.9)", anchor: str = "start") -> str:
    w = ancho(texto, size, peso=peso) + 24
    h = size + 13
    x0 = x - w / 2 if anchor == "middle" else x
    return (f'<rect x="{x0:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h}" rx="{h / 2}" fill="{fondo}" stroke="{borde}"/>'
            + t(x0 + w / 2, y + h / 2 + size * .36, texto, size=size, color=color, anchor="middle", peso=peso))


def defs_comunes() -> str:
    return f"""
  <linearGradient id="cielo" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#B9BCE8"/><stop offset=".5" stop-color="#E9DCE6"/><stop offset=".64" stop-color="#E6DFEC"/><stop offset=".78" stop-color="#E4E2F1"/><stop offset="1" stop-color="#D8D6EA"/></linearGradient>
  <radialGradient id="sol"><stop offset="0" stop-color="#FFE2CE" stop-opacity=".95"/><stop offset=".55" stop-color="#FFE2CE" stop-opacity=".35"/><stop offset="1" stop-color="#FFE2CE" stop-opacity="0"/></radialGradient>
  <radialGradient id="luz"><stop offset="0" stop-color="#B8A6FF" stop-opacity=".5"/><stop offset="1" stop-color="#B8A6FF" stop-opacity="0"/></radialGradient>
  <radialGradient id="mt1"><stop offset="0" stop-color="#CDCCEA"/><stop offset=".8" stop-color="#CDCCEA"/><stop offset="1" stop-color="#CDCCEA" stop-opacity="0"/></radialGradient>
  <radialGradient id="mt2"><stop offset="0" stop-color="#B6B8DF"/><stop offset=".8" stop-color="#B6B8DF"/><stop offset="1" stop-color="#B6B8DF" stop-opacity="0"/></radialGradient>
  <radialGradient id="mt3"><stop offset="0" stop-color="#9EA3D2"/><stop offset=".76" stop-color="#9EA3D2"/><stop offset="1" stop-color="#9EA3D2" stop-opacity="0"/></radialGradient>
  <linearGradient id="suelo" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#E4E2F1" stop-opacity="0"/><stop offset=".45" stop-color="#E4E2F1"/><stop offset="1" stop-color="#D8D6EA"/></linearGradient>
  <linearGradient id="cristal" x1="0" y1="0" x2=".45" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".9"/><stop offset=".55" stop-color="#fff" stop-opacity=".76"/><stop offset="1" stop-color="#fff" stop-opacity=".82"/></linearGradient>
  <linearGradient id="marca" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#5B3BFF"/><stop offset=".5" stop-color="#8E3BFF"/><stop offset="1" stop-color="#C9348A"/></linearGradient>
  <linearGradient id="anilloG" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FF5A7E"/><stop offset=".5" stop-color="#A63BFF"/><stop offset="1" stop-color="#5B3BFF"/></linearGradient>
  <filter id="sombra" x="-20%" y="-20%" width="140%" height="170%"><feDropShadow dx="0" dy="20" stdDeviation="20" flood-color="#281E64" flood-opacity=".22"/></filter>"""


def paisaje(w: int, h: int) -> str:
    return f"""
  <rect width="{w}" height="{h}" fill="url(#cielo)"/>
  <ellipse class="luz" cx="{w * .08:.0f}" cy="{-h * .1:.0f}" rx="{w * .32:.0f}" ry="{h * .7:.0f}" fill="url(#luz)"/>
  <g class="sol"><ellipse cx="{w * .62:.0f}" cy="{h * .34:.0f}" rx="{h * .95:.0f}" ry="{h * .95:.0f}" fill="url(#sol)"/></g>
  <g class="monte m1"><ellipse cx="{w * .16:.0f}" cy="{h:.0f}" rx="{w * .46:.0f}" ry="{h * .62:.0f}" fill="url(#mt1)"/></g>
  <g class="monte m2"><ellipse cx="{w * .86:.0f}" cy="{h:.0f}" rx="{w * .5:.0f}" ry="{h * .54:.0f}" fill="url(#mt2)"/></g>
  <g class="monte m3"><ellipse cx="{w * .48:.0f}" cy="{h * 1.06:.0f}" rx="{w * .64:.0f}" ry="{h * .4:.0f}" fill="url(#mt3)"/></g>
  <rect y="{h * .78:.0f}" width="{w}" height="{h * .22 + 1:.0f}" fill="url(#suelo)"/>"""


def ventana(x: float, y: float, w: float, h: float, r: float = 28, cls: str = "") -> str:
    return (f'<g class="{cls}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="url(#cristal)" filter="url(#sombra)"/>'
            f'<rect x="{x + .5}" y="{y + .5}" width="{w - 1}" height="{h - 1}" rx="{r - .5}" fill="none" stroke="#fff" stroke-opacity=".9"/></g>')


CSS_BASE = """
  .s{font-family:'Funnel Sans',system-ui,sans-serif}
  .d{font-family:'Funnel Display','Funnel Sans',system-ui,sans-serif;letter-spacing:-.02em}
  .num{font-variant-numeric:tabular-nums}
  .m1{animation:deriva 26s ease-in-out infinite alternate}
  .m2{animation:deriva 30s ease-in-out infinite alternate-reverse}
  .m3{animation:deriva 22s ease-in-out infinite alternate;animation-delay:-6s}
  .sol{animation:sube 16s ease-in-out infinite alternate}
  .luz{animation:late 12s ease-in-out infinite alternate}
  @keyframes deriva{from{transform:translateX(-12px)}to{transform:translateX(12px)}}
  @keyframes sube{from{transform:translateY(0)}to{transform:translateY(10px)}}
  @keyframes late{from{opacity:.6}to{opacity:1}}
  @keyframes dibuja{0%{stroke-dashoffset:1;opacity:1}38%{stroke-dashoffset:0}93%{stroke-dashoffset:0;opacity:1}99%,100%{stroke-dashoffset:0;opacity:0}}
  @keyframes pulso{0%{transform:scale(1);opacity:.85}70%,100%{transform:scale(2.6);opacity:0}}
  .pulso{transform-box:fill-box;transform-origin:center;animation:pulso 2.2s cubic-bezier(.22,1,.36,1) infinite}
"""
CSS_QUIETO = "\n  @media (prefers-reduced-motion:reduce){*{animation:none!important}}\n"


def fuentes_css(cuerpo: str) -> str:
    """@font-face con Funnel Display y Funnel Sans recortadas a los caracteres del SVG."""
    texto = unescape(" ".join(re.findall(r">([^<>]+)<", cuerpo))) + " 0123456789,.%€·"
    css = ""
    for fam, fichero in (("Funnel Display", "funnel-display.woff2"), ("Funnel Sans", "funnel-sans.woff2")):
        f = TTFont(WEB / fichero)
        op = subset.Options()
        op.flavor = "woff2"
        op.layout_features = ["kern", "liga", "tnum", "lnum", "case"]
        op.name_IDs = [1, 2]
        op.notdef_outline = True
        sub = subset.Subsetter(op)
        sub.populate(text=texto)
        sub.subset(f)
        buf = io.BytesIO()
        f.flavor = "woff2"
        f.save(buf)
        b64 = base64.b64encode(buf.getvalue()).decode()
        css += f"@font-face{{font-family:'{fam}';src:url(data:font/woff2;base64,{b64}) format('woff2');font-weight:300 800}}\n"
    return css


def svg(w: int, h: int, titulo: str, desc: str, cuerpo: str, css: str) -> str:
    estilo = fuentes_css(cuerpo) + CSS_BASE + css + CSS_QUIETO
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="ti de">'
            f'<title id="ti">{escape(titulo)}</title><desc id="de">{escape(desc)}</desc>'
            f'<style>{estilo}</style><defs>{defs_comunes()}</defs>{cuerpo}</svg>')


def ruta(puntos: list[tuple[float, float]]) -> str:
    return "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in puntos)


def serie(n: int, base: float = 100, ola: float = 9, ruido: float = 3.2, semilla: int = 3) -> list[float]:
    """Lo habitual con su ritmo semanal y unas ventas reales que lo siguen con algo de ruido."""
    s = semilla
    esperado, real = [], []
    for d in range(n):
        e = base + ola * math.sin(2 * math.pi * (d + 1) / 7) + 3 * math.sin(2 * math.pi * d / 30)
        s = (s * 1103515245 + 12345) % 2 ** 31
        r = e + (s / 2 ** 31 - .5) * 2 * ruido
        esperado.append(e)
        real.append(r)
    return esperado + real


def grafico(x: float, y: float, w: float, h: float, esperado: list[float], real: list[float] | list[list[float]],
            desde: int | tuple[int, int] | None, aviso: int | None, lo: float, hi: float, retraso: float = 0, cls: str = "") -> str:
    """Ventas frente a lo habitual: banda de margen normal, lo habitual en discontinua y las ventas reales."""
    n = len(esperado)
    X = lambda i: x + i * w / (n - 1)
    Y = lambda v: y + h - (v - lo) / (hi - lo) * h
    banda = [(X(i), Y(e * 1.08)) for i, e in enumerate(esperado)] + [(X(i), Y(esperado[i] * .92)) for i in range(n - 1, -1, -1)]
    g = f'<path d="{ruta(banda)}Z" fill="{AC}" fill-opacity=".1"/>'
    g += f'<path d="{ruta([(X(i), Y(e)) for i, e in enumerate(esperado)])}" fill="none" stroke="{TX3}" stroke-width="1.6" stroke-dasharray="5 5" stroke-opacity=".75"/>'
    if desde is not None:
        d0, d1 = desde if isinstance(desde, tuple) else (desde, n - 1)
        x0z, x1z = X(d0) - (6 if d0 == d1 else 0), X(d1) + 6
        g += (f'<rect class="zona {cls}" x="{x0z:.1f}" y="{y - 6}" width="{x1z - x0z:.1f}" height="{h + 12}" rx="10" '
              f'fill="{BAJA}" fill-opacity=".09" style="animation-delay:{retraso}s;animation-fill-mode:backwards"/>')
    reales = real if isinstance(real[0], list) else [real]
    for k, r in enumerate(reales):
        col = TX if len(reales) == 1 else ("#3A3570", "#6A66A0", "#9893C4")[k % 3]
        g += (f'<path class="linea" pathLength="1" stroke-dasharray="1" d="{ruta([(X(i), Y(v)) for i, v in enumerate(r)])}" fill="none" '
              f'stroke="{col}" stroke-width="{2.6 if len(reales) == 1 else 2}" stroke-linejoin="round" stroke-linecap="round" style="animation-delay:{retraso}s;animation-fill-mode:backwards"/>')
    if aviso is not None:
        cx, cy = X(aviso), Y(reales[0][aviso])
        g += (f'<g class="aviso" style="animation-delay:{retraso}s;animation-fill-mode:backwards"><circle class="pulso" cx="{cx:.1f}" cy="{cy:.1f}" r="7" fill="none" stroke="{BAJA}" stroke-width="2"/>'
              f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="6" fill="#fff" stroke="{BAJA}" stroke-width="3"/></g>')
    return g



# ------------------------------------------------------------------ el logo: el catalejo en 3D, en reposo
def catalejo(x: float, y: float, lado: float) -> str:
    """El logo de la app (LOGO en src/vigia/web/app.js) en su postura de reposo, con la misma geometría 3D:
    tramos cilíndricos y cónicos vistos en perspectiva, pintados de lejos a cerca y rellenos del degradado del fondo."""
    W, C, D, S, L, N, TR = 40, 20, 45, 1.95, 14.6, 56, 1.5
    tramos = [(0, 2.3, .95, .95, None), (2.3, 7.4, 1.45, 1.45, [4.9]), (7.4, 8.3, 1.95, 1.95, "macizo"), (8.3, L, 2.1, 2.85, [11.3])]
    norm = lambda a: [v / math.sqrt(sum(w * w for w in a)) for v in a]
    sm = lambda a, b: [a[i] + b[i] for i in range(3)]
    ml = lambda a, k: [v * k for v in a]
    dt = lambda a, b: sum(a[i] * b[i] for i in range(3))
    cz = lambda a, b: [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
    d = norm([math.cos(math.radians(-34)) * .93, math.sin(math.radians(-34)) * .93, .37])
    E = sm([-.35, .55, 0], ml(d, -L / 2))
    u = norm(cz(d, [0, 0, 1])); v = cz(d, u)
    cam = [0, 0, D]
    proy = lambda q: (C + S * q[0] * D / (D - q[2]), C + S * q[1] * D / (D - q[2]))
    circ = lambda c, r: [sm(c, sm(ml(u, r * math.cos(2 * math.pi * i / N)), ml(v, r * math.sin(2 * math.pi * i / N)))) for i in range(N)]

    def envolvente(pts):
        pts = sorted(pts)
        x = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
        inf, sup = [], []
        for q in pts:
            while len(inf) > 1 and x(inf[-2], inf[-1], q) <= 0: inf.pop()
            inf.append(q)
        for q in reversed(pts):
            while len(sup) > 1 and x(sup[-2], sup[-1], q) <= 0: sup.pop()
            sup.append(q)
        return inf[:-1] + sup[:-1]

    ruta = lambda pts, cerrar=True: "M" + "L".join(f"{a:.2f} {b:.2f}" for a, b in pts) + ("Z" if cerrar else "")
    piezas = []
    for x0, x1, r0, r1, extra in tramos:
        c0, c1 = sm(E, ml(d, x0)), sm(E, ml(d, x1))
        piezas.append(((c0[2] + c1[2]) / 2, x0, x1, r0, r1, extra, c0, c1))
    g = ""
    for _, x0, x1, r0, r1, extra, c0, c1 in sorted(piezas):
        k0, k1 = circ(c0, r0), circ(c1, r1)
        relleno = "#fff" if extra == "macizo" else "url(#logoF)"
        g += f'<path d="{ruta(envolvente([proy(q) for q in k0 + k1]))}" fill="{relleno}" stroke="#fff" stroke-width="{TR}" stroke-linejoin="round"/>'
        for xj in (extra if isinstance(extra, list) else []):
            c = sm(E, ml(d, xj)); r = r0 + (r1 - r0) * (xj - x0) / (x1 - x0); arcos, arco = [], []
            for i in range(N + 1):
                an = 2 * math.pi * i / N; w = sm(ml(u, math.cos(an)), ml(v, math.sin(an))); q = sm(c, ml(w, r))
                if dt(w, [cam[j] - q[j] for j in range(3)]) > 0: arco.append(proy(q))
                elif arco: arcos.append(arco); arco = []
            if arco: arcos.append(arco)
            g += "".join(f'<path d="{ruta(a, False)}" fill="none" stroke="#fff" stroke-width="{TR * .7}" stroke-linecap="round" opacity=".6"/>' for a in arcos)
        if dt(d, [cam[j] - c1[j] for j in range(3)]) > 0 and x0 > 0:          # la boca que mira hacia nosotros
            lente = x1 == L
            g += f'<path d="{ruta([proy(q) for q in k1])}" fill="{"url(#logoC)" if lente else "url(#logoF)"}" stroke="#fff" stroke-width="{TR}"/>'
            if lente:
                q = proy(sm(c1, sm(ml(u, -.42 * r1), ml(v, -.42 * r1))))
                g += f'<circle cx="{q[0]:.2f}" cy="{q[1]:.2f}" r=".55" fill="#fff" opacity=".9"/>'
    r = 2.6
    estrella = (f'<path class="brillo" fill="#fff" d="M33.4 {6.6 - r}l{r * .32:.3f} {r * .68:.3f} {r * .68:.3f} {r * .32:.3f}-{r * .68:.3f} {r * .32:.3f}'
                f'-{r * .32:.3f} {r * .68:.3f}-{r * .32:.3f}-{r * .68:.3f}-{r * .68:.3f}-{r * .32:.3f} {r * .68:.3f}-{r * .32:.3f}z"/>')
    return (f'<svg x="{x}" y="{y}" width="{lado}" height="{lado}" viewBox="0 0 {W} {W}">'
            f'<defs><linearGradient id="logoF" gradientUnits="userSpaceOnUse" x1="2" y1="6" x2="38" y2="34"><stop offset="0" stop-color="#5B3BFF"/>'
            f'<stop offset=".38" stop-color="#A63BFF"/><stop offset=".72" stop-color="#FF4F87"/><stop offset="1" stop-color="#FF9A5C"/></linearGradient>'
            f'<radialGradient id="logoC" cx=".35" cy=".35" r=".8"><stop offset="0" stop-color="#fff" stop-opacity=".55"/><stop offset=".6" stop-color="#C9B8FF" stop-opacity=".35"/>'
            f'<stop offset="1" stop-color="#6E3BF5" stop-opacity=".55"/></radialGradient></defs>'
            f'<rect width="{W}" height="{W}" rx="12.5" fill="url(#logoF)"/>{g}{estrella}</svg>')


# ------------------------------------------------------------------ 1. cabecera
def cabecera() -> str:
    W, H = 1280, 420
    c = paisaje(W, H)
    # bloque de marca
    c += pastilla(64, 64, "IndesIAhack 2026 · Reto Restaurant Brands Europe", size=13, color=AC)
    c += f'<rect x="64" y="104" width="68" height="68" rx="21" fill="#5B3BFF" opacity=".25" filter="url(#sombra)"/>' + catalejo(64, 104, 68)
    c += t(148, 160, "Vigía", cls="d", size=66, peso=750)
    c += lineas(66, 222, ["Detecta, prioriza y explica las anomalías y los", "cambios de tendencia en las ventas de unos",
                          "1.300 restaurantes, en el idioma de negocio."], paso=31, size=22, color=TX2, peso=500)
    xc = 64
    for txt in ("Burger King · Popeyes · Tim Hortons", "España · Portugal · Italia", "En 4 idiomas"):
        c += pastilla(xc, 330, txt, size=13.5)
        xc += ancho(txt, 13.5, peso=600) + 24 + 10
    # ventana con una alerta de ejemplo
    vx, vy, vw, vh = 712, 52, 508, 316
    c += ventana(vx, vy, vw, vh)
    rc = (vx + 58, vy + 62)
    L = 2 * math.pi * 27
    c += (f'<circle cx="{rc[0]}" cy="{rc[1]}" r="27" fill="none" stroke="{PISTA}" stroke-width="7"/>'
          f'<circle class="anillo" cx="{rc[0]}" cy="{rc[1]}" r="27" fill="none" stroke="url(#anilloG)" stroke-width="7" stroke-linecap="round" '
          f'pathLength="100" stroke-dasharray="80 100" transform="rotate(-90 {rc[0]} {rc[1]})"/>')
    c += t(rc[0], rc[1] + 7, "80", cls="d num", size=20, peso=700, anchor="middle")
    c += t(vx + 100, vy + 52, "Restaurante de ejemplo · Drive", size=13, color=TX3, peso=500)
    c += t(vx + 100, vy + 77, "Cambio de nivel: cae un 18 %", cls="d", size=21, peso=700)
    c += pastilla(vx + vw - 28 - ancho("Prioridad alta", 12.5, peso=600) - 24, vy + 34, "Prioridad alta", size=12.5,
                  fondo="#FFE4EA", color="#BE123C", borde="#FFD0DA")
    datos = serie(60, semilla=11)
    esp, real = datos[:60], datos[60:]
    real = [r if i < 42 else r * .82 for i, r in enumerate(real)]
    c += grafico(vx + 30, vy + 118, vw - 60, 136, esp, real, desde=42, aviso=50, lo=62, hi=124)
    c += pastilla(vx + 30 + (vw - 60) * 50 / 59 - 150, vy + 104, "Vigía avisa a los 8 días", size=12, color=BAJA, borde="#FFD0DA", fondo="#FFF5F7")
    ly = vy + vh - 26
    c += (f'<line x1="{vx + 30}" x2="{vx + 52}" y1="{ly - 4}" y2="{ly - 4}" stroke="{TX}" stroke-width="2.6" stroke-linecap="round"/>'
          + t(vx + 60, ly, "Ventas", size=12.5, color=TX2)
          + f'<line x1="{vx + 120}" x2="{vx + 142}" y1="{ly - 4}" y2="{ly - 4}" stroke="{TX3}" stroke-width="1.6" stroke-dasharray="5 4"/>'
          + t(vx + 150, ly, "Lo habitual", size=12.5, color=TX2)
          + f'<rect x="{vx + 240}" y="{ly - 10}" width="16" height="11" rx="3" fill="{AC}" fill-opacity=".14"/>'
          + t(vx + 264, ly, "Margen normal", size=12.5, color=TX2))
    css = """
  .brillo{transform-box:fill-box;transform-origin:center;animation:brillo 4.5s ease-in-out infinite}
  @keyframes brillo{0%,70%,100%{opacity:1;transform:scale(1)}80%{opacity:.55;transform:scale(.7)}88%{opacity:1;transform:scale(1.15)}}
  .linea{animation:dibuja 9s cubic-bezier(.4,0,.2,1) infinite}
  .zona{animation:aparece 9s ease infinite}
  .aviso{animation:aparece2 9s ease infinite}
  .anillo{animation:anillo 9s cubic-bezier(.22,1,.36,1) infinite}
  @keyframes aparece{0%,30%{opacity:0}40%,93%{opacity:1}99%,100%{opacity:0}}
  @keyframes aparece2{0%,36%{opacity:0}42%,93%{opacity:1}99%,100%{opacity:0}}
  @keyframes anillo{0%,38%{stroke-dasharray:0 100}52%,93%{stroke-dasharray:80 100}100%{stroke-dasharray:80 100}}
"""
    return svg(W, H, "Vigía", "Vigía detecta, prioriza y explica anomalías en las ventas de restaurantes. "
               "Ejemplo: un cambio de nivel en el que las ventas caen un 18 % frente a lo habitual, con prioridad 80.", c, css)


# ------------------------------------------------------------------ 2. pipeline
ICONOS = {
    "datos": '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
    "habitual": '<path d="M3 15c3-6 5-6 8-2s5 4 10-4"/><path d="M3 19h18" stroke-dasharray="2 3"/>',
    "deteccion": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4M8 11h1.5l1-2 1.5 4 1-2H15"/>',
    "prioridad": '<circle cx="12" cy="12" r="9"/><path d="M12 3a9 9 0 0 1 8.5 12"/><path d="M12 8v4l2.5 1.5"/>',
    "ia": '<path d="M12 3l1.9 5.8L20 10l-5 3.6L16.8 20 12 16.4 7.2 20 9 13.6 4 10l6.1-1.2z"/>',
    "app": '<path d="M9 4L3 6v14l6-2 6 2 6-2V4l-6 2z"/><path d="M9 4v14M15 6v14"/>',
}


def pipeline() -> str:
    W, H = 1280, 520
    c = paisaje(W, H)
    c += t(40, 66, "Cómo funciona", cls="d", size=36, peso=720)
    c += t(40, 98, "De las ventas en bruto a una lista priorizada y explicada, con un solo comando:", size=17, color=TX2, peso=500)
    c += pastilla(40 + ancho("De las ventas en bruto a una lista priorizada y explicada, con un solo comando:", 17, peso=500) + 10, 79,
                  "vigia ejecutar", size=14, color=AC)
    pasos = [
        ("datos", "Datos", ["Ventas diarias por", "restaurante y canal,", "calendario y fichas", "de los locales."], "io.py"),
        ("habitual", "Lo habitual", ["Lo esperado para cada", "día: el propio local,", "el calendario y los", "locales comparables."], "baseline.py"),
        ("deteccion", "Detección", ["Días atípicos,", "cambios de nivel", "y de tendencia, y", "movimientos", "de mercado."], "detect.py"),
        ("prioridad", "Prioridad", ["De 0 a 100 según", "impacto en euros,", "severidad y", "persistencia."], "prioritize.py"),
        ("ia", "Explicación con IA", ["Qué pasa y qué", "revisar, en lenguaje", "de negocio. La IA", "redacta; las cifras", "son del motor."], "explain.py · genai.py"),
        ("app", "App", ["Un único HTML, sin", "servidor: mapa,", "briefing, alertas,", "la red y tareas."], "web.py"),
    ]
    x0, y0, cw, ch, gap = 40, 136, 180, 286, 24
    # raíl inferior con el punto que recorre el proceso
    ry = y0 + ch + 40
    c += f'<line x1="{x0 + cw / 2}" x2="{x0 + 5 * (cw + gap) + cw / 2}" y1="{ry}" y2="{ry}" stroke="{AC}" stroke-opacity=".22" stroke-width="4" stroke-linecap="round"/>'
    for k, (ic, tit, desc, fich) in enumerate(pasos):
        x = x0 + k * (cw + gap)
        c += ventana(x, y0, cw, ch, r=26)
        c += f'<rect class="foco" x="{x + 1}" y="{y0 + 1}" width="{cw - 2}" height="{ch - 2}" rx="25" fill="none" stroke="{AC}" stroke-width="2.5" style="animation-delay:{k * 2}s"/>'
        c += (f'<g transform="translate({x + 22} {y0 + 22})"><rect width="46" height="46" rx="14" fill="{AC}" fill-opacity=".1"/>'
              f'<g transform="translate(11 11)" fill="none" stroke="{AC}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{ICONOS[ic]}</g></g>')
        c += t(x + cw - 22, y0 + 52, f"{k + 1}", cls="d num", size=30, peso=700, color="rgba(91,59,255,.28)", anchor="end")
        c += t(x + 22, y0 + 104, tit, cls="d", size=19 if len(tit) < 14 else 16.5, peso=700)
        c += lineas(x + 22, y0 + 134, desc, paso=21, size=14, color=TX2)
        c += pastilla(x + 22, y0 + ch - 46, fich, size=12, color=AC, fondo="rgba(91,59,255,.08)", borde="rgba(91,59,255,.16)")
        c += f'<circle cx="{x + cw / 2}" cy="{ry}" r="5" fill="#fff" stroke="{AC}" stroke-opacity=".5" stroke-width="2"/>'
        if k < 5:
            cx = x + cw + gap / 2
            c += (f'<circle cx="{cx}" cy="{y0 + ch / 2}" r="15" fill="#fff" stroke="rgba(91,59,255,.2)"/>'
                  f'<path d="M{cx - 3} {y0 + ch / 2 - 6}l6 6-6 6" fill="none" stroke="{AC}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>')
    c += (f'<g class="viaje"><circle class="pulso" cx="{x0 + cw / 2}" cy="{ry}" r="9" fill="none" stroke="{AC}" stroke-width="2"/>'
          f'<circle cx="{x0 + cw / 2}" cy="{ry}" r="9" fill="url(#marca)"/></g>')
    paso = cw + gap
    kf = []
    for k in range(6):
        a, b = k * 2 / 12 * 100, (k * 2 + 1.3) / 12 * 100
        kf.append(f"{a:.2f}%,{b:.2f}%{{transform:translateX({k * paso}px)}}")
    css = f"""
  .foco{{opacity:0;animation:foco 12s ease infinite}}
  @keyframes foco{{0%{{opacity:0}}3%,14%{{opacity:1}}17%,100%{{opacity:0}}}}
  .viaje{{animation:viaje 12s cubic-bezier(.65,0,.35,1) infinite}}
  @keyframes viaje{{{''.join(kf)}100%{{transform:translateX({5 * paso}px)}}}}
"""
    return svg(W, H, "Cómo funciona Vigía", "Seis pasos: datos, lo habitual, detección, prioridad, explicación con IA y la app.", c, css)


# ------------------------------------------------------------------ 3. qué detecta
def deteccion() -> str:
    W, H = 1280, 500
    c = paisaje(W, H)
    c += t(40, 66, "Qué detecta", cls="d", size=36, peso=720)
    c += t(40, 98, "Cada restaurante y canal se compara con lo habitual: su propio historial, el calendario (festivos, campañas) y locales comparables.",
           size=16.5, color=TX2, peso=500)
    n = 40
    d = serie(n, semilla=5)
    esp, real = d[:n], d[n:]
    casos = [
        ("Día atípico", ["Un día que se sale mucho de lo", "habitual: un cierre, una avería,", "un pico puntual."],
         [r * (.55 if i == 26 else 1) for i, r in enumerate(real)], (25, 27), 26),
        ("Cambio de nivel", ["Las ventas cambian de golpe y", "se quedan en el nuevo nivel."],
         [r * (.8 if i >= 21 else 1) for i, r in enumerate(real)], 21, 27),
        ("Cambio de tendencia", ["Se van separando poco a poco", "de lo habitual, semana a", "semana."],
         [r * (1 - max(0, i - 14) * .011) for i, r in enumerate(real)], 14, 30),
        ("Movimiento de mercado", ["Se mueve todo un país a la vez:", "un solo aviso, no uno por local."],
         [[(r + o) * (.87 if i >= 24 else 1) for i, r in enumerate(serie(n, base=100, semilla=s)[n:])] for s, o in ((7, 6), (9, 0), (13, -6))], 24, 26),
    ]
    x0, y0, cw, ch, gap = 40, 132, 282, 300, 24
    for k, (tit, desc, r, desde, aviso) in enumerate(casos):
        x = x0 + k * (cw + gap)
        c += ventana(x, y0, cw, ch, r=26)
        c += t(x + 24, y0 + 42, tit, cls="d", size=20, peso=700)
        c += grafico(x + 24, y0 + 70, cw - 48, 118, esp, r, desde=desde, aviso=aviso, lo=55, hi=125, retraso=k * .5)
        c += lineas(x + 24, y0 + 228, desc, paso=21, size=14, color=TX2)
    ly = H - 30
    c += (f'<line x1="40" x2="62" y1="{ly - 4}" y2="{ly - 4}" stroke="{TX}" stroke-width="2.6" stroke-linecap="round"/>' + t(70, ly, "Ventas", size=13, color=TX2)
          + f'<line x1="134" x2="156" y1="{ly - 4}" y2="{ly - 4}" stroke="{TX3}" stroke-width="1.6" stroke-dasharray="5 4"/>' + t(164, ly, "Lo habitual", size=13, color=TX2)
          + f'<rect x="260" y="{ly - 11}" width="16" height="12" rx="3" fill="{AC}" fill-opacity=".14"/>' + t(284, ly, "Margen normal", size=13, color=TX2)
          + f'<rect x="398" y="{ly - 11}" width="16" height="12" rx="3" fill="{BAJA}" fill-opacity=".16"/>' + t(422, ly, "Lo que se aparta", size=13, color=TX2)
          + f'<circle cx="554" cy="{ly - 5}" r="5" fill="#fff" stroke="{BAJA}" stroke-width="2.6"/>' + t(566, ly, "Cuándo avisa Vigía", size=13, color=TX2))
    css = """
  .linea{animation:dibuja 10s cubic-bezier(.4,0,.2,1) infinite}
  .zona{animation:aparece 10s ease infinite}
  .aviso{animation:aparece2 10s ease infinite}
  @keyframes aparece{0%,28%{opacity:0}38%,93%{opacity:1}99%,100%{opacity:0}}
  @keyframes aparece2{0%,34%{opacity:0}40%,93%{opacity:1}99%,100%{opacity:0}}
"""
    return svg(W, H, "Qué detecta Vigía", "Cuatro tipos de aviso frente a lo habitual: día atípico, cambio de nivel, cambio de tendencia y movimiento de mercado.", c, css)


# ------------------------------------------------------------------ 4. prioridad
def arco(cx: float, cy: float, r: float, g0: float, g1: float) -> str:
    p = lambda g: (cx + r * math.cos(math.radians(g - 90)), cy + r * math.sin(math.radians(g - 90)))
    (x0, y0), (x1, y1) = p(g0), p(g1)
    return f"M{x0:.1f} {y0:.1f}A{r} {r} 0 {1 if g1 - g0 > 180 else 0} 1 {x1:.1f} {y1:.1f}"


def prioridad() -> str:
    import yaml
    cfg = yaml.safe_load((RAIZ / "config" / "default.yaml").read_text(encoding="utf-8"))["priorizacion"]
    wi, ws, wp = cfg["peso_impacto"], cfg["peso_severidad"], cfg["peso_persistencia"]
    ref = cfg["impacto_ref_eur"]
    # ejemplo: 10.000 € desviados, 7 veces lo que suele variar, 21 días
    I = 10000 / (10000 + ref)
    S = 7 / (7 + 3)
    P = min(1.0, 21 / 21)
    score = round(100 * I ** wi * S ** ws * P ** wp)
    coma = lambda v: f"{v:.2f}".replace(".", ",")
    pesof = lambda v: f"{v:g}".replace(".", ",")
    eur = lambda v: f"{v:,.0f}".replace(",", ".") + " €"

    W, H = 1280, 580
    c = paisaje(W, H)
    c += t(40, 66, "Cómo se puntúa la prioridad", cls="d", size=36, peso=720)
    c += t(40, 98, "Tres preguntas por alerta. Se combinan en una media geométrica ponderada: para llegar arriba hace falta algo de las tres.",
           size=16.5, color=TX2, peso=500)
    factores = [
        ("Impacto", "¿Cuánto dinero hay en juego?", I, wi, ["Euros desviados frente a lo esperado", "(si sigue abierta, proyectados a 4", f"semanas). Ejemplo: {eur(10000)}."]),
        ("Severidad", "¿Cuánto se sale de lo normal?", S, ws, ["Frente a lo que suele variar ese", "restaurante en ese canal.", "Ejemplo: 7 veces más."]),
        ("Persistencia", "¿Cuánto dura?", P, wp, ["Días que lleva el episodio;", "a las tres semanas cuenta entera.", "Ejemplo: 21 días."]),
    ]
    x0, y0, cw, ch, gap = 40, 132, 272, 318, 26
    for k, (tit, preg, v, peso, desc) in enumerate(factores):
        x = x0 + k * (cw + gap)
        c += ventana(x, y0, cw, ch, r=26)
        c += pastilla(x + cw - 20 - ancho(f"peso {pesof(peso)}", 12.5, peso=600) - 24, y0 + 20, f"peso {pesof(peso)}", size=12.5, color=AC,
                      fondo="rgba(91,59,255,.08)", borde="rgba(91,59,255,.16)")
        cx, cy, r = x + cw / 2, y0 + 118, 60
        c += f'<path d="{arco(cx, cy, r, -135, 135)}" fill="none" stroke="{PISTA}" stroke-width="12" stroke-linecap="round"/>'
        c += (f'<path class="arco" pathLength="100" stroke-dasharray="100 100" d="{arco(cx, cy, r, -135, -135 + 270 * v)}" fill="none" stroke="{AC}" '
              f'stroke-width="12" stroke-linecap="round" style="animation-delay:{k * .45}s;animation-fill-mode:backwards"/>')
        c += t(cx, cy + 10, coma(v), cls="d num", size=32, peso=700, anchor="middle")
        c += t(cx, cy + 32, "de 1", size=12.5, color=TX3, anchor="middle")
        c += t(cx, y0 + 216, tit, cls="d", size=21, peso=700, anchor="middle")
        c += t(cx, y0 + 240, preg, size=13.5, color=AC, peso=600, anchor="middle")
        c += lineas(cx, y0 + 266, desc, paso=19, size=13.5, color=TX2, anchor="middle")
        if k < 2:
            sx = x + cw + gap / 2
            c += f'<circle cx="{sx}" cy="{y0 + 118}" r="17" fill="#fff" stroke="rgba(91,59,255,.2)"/>' + t(sx, y0 + 125, "×", cls="d", size=22, color=AC, anchor="middle", peso=600)
    sx = x0 + 3 * (cw + gap) - gap / 2
    c += f'<circle cx="{sx}" cy="{y0 + 118}" r="17" fill="#fff" stroke="rgba(91,59,255,.2)"/>' + t(sx, y0 + 126, "=", cls="d", size=22, color=AC, anchor="middle", peso=600)
    # resultado
    rx = x0 + 3 * (cw + gap)
    rw = W - 40 - rx
    c += ventana(rx, y0, rw, ch, r=26)
    cx, cy = rx + rw / 2, y0 + 120
    c += (f'<circle cx="{cx}" cy="{cy}" r="74" fill="none" stroke="{PISTA}" stroke-width="15"/>'
          f'<circle class="final" cx="{cx}" cy="{cy}" r="74" fill="none" stroke="url(#anilloG)" stroke-width="15" stroke-linecap="round" '
          f'pathLength="100" stroke-dasharray="{score} 100" transform="rotate(-90 {cx} {cy})"/>')
    c += f'<g class="cifra">{t(cx, cy + 18, str(score), cls="d num", size=54, peso=750, anchor="middle")}</g>'
    c += t(cx, y0 + 230, "Prioridad alta", cls="d", size=21, peso=700, anchor="middle")
    um = (f"Alta ≥ {cfg['umbral_alta']}", f"Media ≥ {cfg['umbral_media']}", f"Baja < {cfg['umbral_media']}")
    anchos = [ancho(u, 12.5, peso=600) + 24 for u in um]
    xx = cx - (sum(anchos) + 16) / 2
    for u, a, (f, col) in zip(um, anchos, (("#FFE4EA", "#BE123C"), ("#F1ECFF", AC), ("rgba(255,255,255,.8)", TX2))):
        c += pastilla(xx, y0 + 250, u, size=12.5, fondo=f, color=col)
        xx += a + 8
    c += lineas(cx, y0 + 298, ["Las subidas pesan ×" + pesof(cfg["factor_subidas"]) + " y las recuperaciones ×" + pesof(cfg["factor_recuperacion"]) + "."],
                size=12.5, color=TX3, anchor="middle")
    # fórmula
    fy = y0 + ch + 30
    c += ventana(40, fy, W - 80, 64, r=32)
    sup = lambda b, e: f'{escape(b)}<tspan dy="-10" font-size="13">{escape(e)}</tspan><tspan dy="10"> </tspan>'
    form = ("prioridad = 100 × " + sup("impacto", pesof(wi)) + "× " + sup("severidad", pesof(ws)) + "× "
            + sup("persistencia", pesof(wp)) + "× ajustes")
    c += f'<text x="{W / 2}" y="{fy + 40}" class="d" font-size="21" font-weight="650" fill="{TX}" text-anchor="middle">{form}</text>'
    c += t(W / 2, H - 10, f"En el ejemplo, {coma(I)}, {coma(S)} y {coma(P)} dan {score} puntos. Pesos y umbrales en config/default.yaml; en la app se ajustan en vivo.",
           size=13, color=TX2, anchor="middle")
    css = f"""
  .arco{{animation:llena 9s cubic-bezier(.22,1,.36,1) infinite}}
  .final{{animation:final 9s cubic-bezier(.22,1,.36,1) infinite}}
  .cifra{{animation:cifra 9s ease infinite}}
  @keyframes llena{{0%{{stroke-dashoffset:100}}18%,93%{{stroke-dashoffset:0;opacity:1}}99%,100%{{stroke-dashoffset:0;opacity:0}}}}
  @keyframes final{{0%,26%{{stroke-dasharray:0 100}}44%,93%{{stroke-dasharray:{score} 100;opacity:1}}99%,100%{{stroke-dasharray:{score} 100;opacity:0}}}}
  @keyframes cifra{{0%,30%{{opacity:0}}42%,93%{{opacity:1}}99%,100%{{opacity:0}}}}
"""
    return svg(W, H, "Cómo se puntúa la prioridad",
               f"Prioridad = 100 × impacto^{pesof(wi)} × severidad^{pesof(ws)} × persistencia^{pesof(wp)} × ajustes. "
               f"Ejemplo con impacto {coma(I)}, severidad {coma(S)} y persistencia {coma(P)}: prioridad {score}, alta.", c, css)


def main() -> None:
    SALIDA.mkdir(parents=True, exist_ok=True)
    for nombre, fn in (("cabecera", cabecera), ("pipeline", pipeline), ("deteccion", deteccion), ("prioridad", prioridad)):
        ruta_svg = SALIDA / f"{nombre}.svg"
        ruta_svg.write_text(fn(), encoding="utf-8", newline="\n")
        print(f"docs/media/{nombre}.svg  {ruta_svg.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
