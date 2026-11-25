"""Genera src/vigia/web/provincias.json: el contorno de cada provincia, ya proyectado para el mapa.

Origen: es-atlas 0.6.0 (licencia MIT), a partir de datos del Instituto Geográfico Nacional (CC BY 4.0).
    curl -sSLO https://unpkg.com/es-atlas@0.6.0/es/provinces.json
    python scripts/mapa_provincias.py provinces.json
Canarias se dibuja en un recuadro, al sureste. Las claves son las provincias tal como las escriben los datos de RBE.
"""
import json
import math
import sys
from pathlib import Path

SALIDA = Path(__file__).parents[1] / "src" / "vigia" / "web" / "provincias.json"
CLAVES = {"01": "alava", "02": "albacete", "03": "alicante", "04": "almeria", "05": "avila", "06": "badajoz", "07": "baleares",
          "08": "barcelona", "09": "burgos", "10": "caceres", "11": "cadiz", "12": "castellon", "13": "ciudad-real",
          "14": "cordoba", "15": "la-coruna", "16": "cuenca", "17": "girona", "18": "granada", "19": "guadalajara",
          "20": "guipuzcoa", "21": "huelva", "22": "huesca", "23": "jaen", "24": "leon", "25": "lleida", "26": "la-rioja",
          "27": "lugo", "28": "madrid", "29": "malaga", "30": "murcia", "31": "navarra", "32": "ourense", "33": "asturias",
          "34": "palencia", "35": "las-palmas", "36": "pontevedra", "37": "salamanca", "38": "tenerife", "39": "cantabria",
          "40": "segovia", "41": "sevilla", "42": "soria", "43": "tarragona", "44": "teruel", "45": "toledo", "46": "valencia",
          "47": "valladolid", "48": "vizcaya", "49": "zamora", "50": "zaragoza", "51": "ceuta", "52": "melilla"}
LON0, LAT1, K, C = -9.45, 43.95, 68.0, math.cos(math.radians(40))


def main(ruta: str) -> None:
    t = json.loads(Path(ruta).read_text(encoding="utf-8"))
    (sx, sy), (tx, ty) = t["transform"]["scale"], t["transform"]["translate"]
    arcos = []
    for arco in t["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in arco:
            x, y = x + dx, y + dy
            pts.append((x * sx + tx, y * sy + ty))
        arcos.append(pts)

    def anillo(ids, clave):
        pts = []
        for i in ids:
            a = arcos[i] if i >= 0 else arcos[~i][::-1]
            pts += a if not pts else a[1:]
        dx, dy = (18.35, 8.1) if clave in ("las-palmas", "tenerife") else (0, 0)
        return [((lo + dx - LON0) * C * K, (LAT1 - la - dy) * K) for lo, la in pts]

    out = {}
    for g in t["objects"]["provinces"]["geometries"]:
        clave = CLAVES.get(g.get("id"))
        if not clave:
            continue
        polis = [g["arcs"]] if g["type"] == "Polygon" else g["arcs"]
        anillos = [anillo(r, clave) for p in polis for r in p]

        def area(p):
            return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1])) / 2
        mayor = max(anillos, key=lambda p: abs(area(p)))
        ar = area(mayor) * 6
        pares = list(zip(mayor, mayor[1:] + mayor[:1]))
        cx = sum((a[0] + b[0]) * (a[0] * b[1] - b[0] * a[1]) for a, b in pares) / ar
        cy = sum((a[1] + b[1]) * (a[0] * b[1] - b[0] * a[1]) for a, b in pares) / ar
        xs, ys = [p[0] for r in anillos for p in r], [p[1] for r in anillos for p in r]
        out[clave] = {"d": "".join("M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in r) + "Z" for r in anillos),
                      "c": [round(cx, 1), round(cy, 1)],
                      "b": [round(v, 1) for v in (min(xs), min(ys), max(xs), max(ys))]}
    ca = [out["las-palmas"]["b"], out["tenerife"]["b"]]
    rec = [min(b[0] for b in ca) - 12, min(b[1] for b in ca) - 12, max(b[2] for b in ca) + 12, max(b[3] for b in ca) + 12]
    todo = [b["b"] for b in out.values()] + [rec]
    vb = [min(b[0] for b in todo) - 8, min(b[1] for b in todo) - 8]
    vb += [max(b[2] for b in todo) + 8 - vb[0], max(b[3] for b in todo) + 8 - vb[1]]
    SALIDA.write_text(json.dumps({"vb": [round(v, 1) for v in vb], "canarias": [round(v, 1) for v in rec], "prov": out},
                                 separators=(",", ":")), encoding="utf-8")
    print(SALIDA, len(out), [round(v) for v in vb])


if __name__ == "__main__":
    main(sys.argv[1])
