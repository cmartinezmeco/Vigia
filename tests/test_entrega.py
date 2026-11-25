"""La entrega anomalias.csv (issue 34): formato exacto, fichero idéntico entre ejecuciones y errores típicos."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from vigia import entrega
from vigia.config import RAIZ

VALIDADOR = RAIZ / "data" / "rbe" / "validar_entrega.py"
oficial = pytest.mark.skipif(not VALIDADOR.exists(), reason="validar_entrega.py no está en data/rbe/")


def _alertas():
    return pd.DataFrame({
        "restaurante_id": ["R002", "R001", "R003", "R001", "R004"],
        "canal": ["sala", "domicilio", "autoking", "domicilio", "sala"],
        "fecha": ["2025-03-11", "2025-03-11", "2025-04-02", "2025-03-11", "2023-07-15"],
        "tipo": ["caida", "subida", "caida", "subida", "caida"],
        "score": [7.5, 7.5, 9.1, 3.0, 8.0],
        "impacto_estimado_eur": [-1200.456, 350.0, -80.0, 10.0, -500.0],
        "metrica": ["ventas", "tickets", "ventas", "tickets", "ventas"],
        "explicacion": ["a", "b", "c", "d", "e"],
    })


def test_formato_columnas_orden_y_periodo():
    df = entrega.formatear(_alertas())
    assert list(df.columns) == entrega.COLUMNAS
    # fuera del periodo del reto (julio de 2023 es histórico) y repetida (R001 domicilio 2025-03-11): fuera
    assert len(df) == 3 and not df.duplicated(["restaurante_id", "canal", "fecha"]).any()
    # por score de mayor a menor; a igual score, por restaurante, canal y fecha
    assert df.restaurante_id.tolist() == ["R003", "R001", "R002"]
    assert df.prioridad.tolist() == ["baja", "media", "alta"]
    assert df.loc[df.restaurante_id == "R001", "recomendacion"].iloc[0].endswith("revisar también el ticket medio.")


def test_el_fichero_pasa_la_comprobacion_propia(tmp_path):
    ruta = entrega.escribir(entrega.formatear(_alertas()), tmp_path / "anomalias.csv")
    assert entrega.comprobar(ruta) == []
    texto = ruta.read_bytes()
    assert b"\r\n" not in texto and texto.startswith(b"restaurante_id,canal,fecha,tipo,score")


@oficial
def test_el_fichero_pasa_el_validador_oficial(tmp_path):
    ruta = entrega.escribir(entrega.formatear(_alertas()), tmp_path / "anomalias.csv")
    ok, texto = entrega.validar_oficial(ruta, VALIDADOR)
    assert ok, texto


ERRORES_TIPICOS = {
    "punto y coma y coma decimal": "restaurante_id;canal;fecha;tipo;score\nR001;sala;2025-03-11;caida;0,92\n",
    "fecha con barras": "restaurante_id,canal,fecha,tipo,score\nR001,sala,11/03/2025,caida,0.92\n",
    "fecha sin ceros": "restaurante_id,canal,fecha,tipo,score\nR001,sala,2025-3-11,caida,0.92\n",
    "fecha con hora": "restaurante_id,canal,fecha,tipo,score\nR001,sala,2025-03-11 00:00:00,caida,0.92\n",
    "tipo con tilde": "restaurante_id,canal,fecha,tipo,score\nR001,sala,2025-03-11,caída,0.92\n",
    "canal en mayúsculas": "restaurante_id,canal,fecha,tipo,score\nR001,Sala,2025-03-11,caida,0.92\n",
    "restaurante mal escrito": "restaurante_id,canal,fecha,tipo,score\nR1,sala,2025-03-11,caida,0.92\n",
    "fila repetida": "restaurante_id,canal,fecha,tipo,score\nR001,sala,2025-03-11,caida,0.92\n"
                     "R001,sala,2025-03-11,subida,0.50\n",
    "score vacío": "restaurante_id,canal,fecha,tipo,score\nR001,sala,2025-03-11,caida,\nR002,sala,2025-03-11,caida,0.5\n",
    "score con coma decimal": 'restaurante_id,canal,fecha,tipo,score\nR001,sala,2025-03-11,caida,"0,92"\n',
    "falta una columna": "restaurante_id,canal,fecha,score\nR001,sala,2025-03-11,0.92\n",
    "fuera del periodo": "restaurante_id,canal,fecha,tipo,score\nR001,sala,2026-10-01,caida,0.92\n",
}


@pytest.mark.parametrize("nombre", ERRORES_TIPICOS)
def test_errores_tipicos_se_detectan(nombre, tmp_path):
    ruta = tmp_path / "mal.csv"
    ruta.write_text(ERRORES_TIPICOS[nombre], encoding="utf-8")
    assert entrega.comprobar(ruta), nombre
    if VALIDADOR.exists():                                  # y el validador oficial también los rechaza
        ok, _ = entrega.validar_oficial(ruta, VALIDADOR)
        assert not ok, nombre


def test_latin1_no_es_utf8(tmp_path):
    ruta = tmp_path / "mal.csv"
    ruta.write_bytes("restaurante_id,canal,fecha,tipo,score,explicacion\nR001,sala,2025-03-11,caida,0.9,caída\n"
                     .encode("latin-1"))
    assert entrega.comprobar(ruta) == ["el fichero no está en UTF-8"]


@pytest.fixture(scope="module")
def datos(tmp_path_factory):
    d = tmp_path_factory.mktemp("rbe")
    rng = np.random.default_rng(0)
    fechas = pd.date_range("2024-01-01", "2024-12-31", freq="D")
    rest, ventas = [], []
    for i in range(12):
        rid = f"R{i + 1:03d}"
        rest.append({"restaurante_id": rid, "marca": "Burger King", "pais": "España", "comunidad_autonoma": "madrid",
                     "provincia": "madrid", "tipologia": "fs", "tamano": "n", "ubicacion": "ordinal", "imagen": "prime",
                     "terraza": "si", "autoking": "si", "distancia_reparto": "m", "estado": "estandar",
                     "primera_venta": "2024-01-01", "ultima_venta": "2024-12-31"})
        nivel = rng.uniform(1500, 4000)
        for f in fechas:
            for canal, peso in (("sala", 1.0), ("domicilio", 0.5)):
                v = nivel * peso * (1.25 if f.day_of_week >= 4 else 1.0) * rng.lognormal(0, 0.06)
                if rid == "R003" and canal == "sala" and f == pd.Timestamp("2024-06-11"):
                    v *= 0.3
                ventas.append({"restaurante_id": rid, "fecha": f.strftime("%Y-%m-%d"), "canal": canal,
                               "ventas": round(v, 2), "tickets": max(1, int(v / 12)), "ticket_medio": 12.0})
    pd.DataFrame(ventas).to_csv(d / "ventas_diarias.csv", index=False)
    pd.DataFrame(rest).to_csv(d / "restaurantes.csv", index=False)
    pd.DataFrame([{"fecha": f.strftime("%Y-%m-%d"), "comunidad_autonoma": "madrid", "provincia": "madrid",
                   "dia_semana": f.day_of_week + 1, "tipo_festivo": "", "laborable": int(f.day_of_week < 5),
                   "vispera_festivo": 0, "post_festivo": 0, "puente": 0, "fin_de_semana_largo": "", "navidad": 0,
                   "semana_santa": 0, "fecha_especial": "", "tipo_dia": "laborable", "periodo_especial": 0}
                  for f in fechas]).to_csv(d / "calendario.csv", index=False)
    return d


def test_dos_ejecuciones_dan_un_fichero_identico(datos, tmp_path):
    r1, df = entrega.generar(datos, tmp_path / "a.csv", usar_modelo=False)
    r2, _ = entrega.generar(datos, tmp_path / "b.csv", usar_modelo=False)
    assert r1.read_bytes() == r2.read_bytes()
    assert ((df.restaurante_id == "R003") & (df.canal == "sala") & (df.fecha == "2024-06-11")).any()
    assert entrega.comprobar(r1) == []
