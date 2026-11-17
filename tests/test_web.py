import json
import threading
import urllib.request

from vigia import web


def _post(base, ruta, datos):
    req = urllib.request.Request(base + ruta, data=json.dumps(datos).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read())


def test_servidor_responde(resultado, tmp_path):
    resultado.cfg["salida"]["dir"] = str(tmp_path)
    srv = web.crear_servidor(resultado, puerto=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        with urllib.request.urlopen(base + "/", timeout=20) as r:
            assert r.read().startswith(b"<!DOCTYPE html>")
        with urllib.request.urlopen(base + "/api/estado", timeout=20) as r:
            estado = json.loads(r.read())
        assert estado["servidor"] is True and estado["ia"] is False
        r = _post(base, "/api/copilot", {"pregunta": "¿Qué caídas hay en Delivery?"})
        assert r["origen"] == "plantilla" and r["alertas"]
        aid = resultado.alertas.alerta_id.iloc[0]
        assert _post(base, "/api/explicar", {"alerta_id": aid})["origen"] == "plantilla"
        assert _post(base, "/api/feedback", {"alerta_id": aid, "valor": "util"})["guardado"] is True
        assert aid in (tmp_path / "feedback.csv").read_text(encoding="utf-8")
    finally:
        srv.shutdown()
        srv.server_close()
