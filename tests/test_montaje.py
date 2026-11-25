"""La aplicación se monta con todas sus partes, cada una una sola vez y en el orden previsto."""
from vigia import montaje


def test_todos_los_ficheros_estan_en_el_montaje():
    for carpeta, partes in (("js", montaje.JS), ("css", montaje.CSS)):
        en_disco = sorted(p.stem for p in (montaje.WEB / carpeta).glob(f"*.{carpeta}"))
        assert sorted(partes) == en_disco, f"web/{carpeta}: añade o quita el fichero en montaje.py"


def test_el_orden_que_importa_se_mantiene():
    assert montaje.JS[0] == "nucleo" and montaje.JS[-1] == "arranque"
    css = montaje.CSS
    assert css[0] == "base" and css.index("cristal") < css.index("movil") < css.index("retro") < css.index("retro-cierre")


def test_el_html_sale_completo():
    html = montaje.construir_html({"prueba": "</script>"})
    for marca in ("/*__CSS__*/", "/*__JS__*/", "/*__DATOS__*/", "/*__FUENTE__*/", "__ROBOT_"):
        assert marca not in html
    assert html.count("</script>") == 3          # tema, datos y lógica: nada se escapa de su bloque
    assert "font/woff2;base64," in html and "montarApp({" in html
