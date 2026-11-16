from vigia import genai


def test_control_de_cifras_detecta_numeros_inventados():
    fuentes = ['{"impacto_eur": -31865.2, "desviacion_pct": -21.3, "dias": 41}', "Acumula −31.865 € en 41 días"]
    assert genai.cifras_no_respaldadas("Pierde 31.865 € (−21,3 %) en 41 días.", fuentes) == set()
    assert genai.cifras_no_respaldadas("Pierde 45.000 € en 41 días.", fuentes) == {"45000"}


def test_ia_que_inventa_cifras_se_descarta(resultado):
    a = resultado.alertas.iloc[0].to_dict()
    r = genai.redactar_alerta(a, lambda sistema, usuario: "Las ventas caen un 99,9 % por una avería. Qué revisar: todo.")
    assert r["origen"] == "plantilla" and "no verificadas" in r["aviso"]


def test_ia_correcta_se_acepta(resultado):
    a = resultado.alertas.iloc[0].to_dict()
    r = genai.redactar_alerta(a, lambda sistema, usuario: a["explicacion"] + " Qué revisar: " + a["recomendacion"])
    assert r["origen"] == "ia"


def test_sin_ia_responde_con_plantilla(resultado):
    r = genai.responder("¿Qué caídas hay en Delivery?", resultado.alertas, None)
    assert r["origen"] == "plantilla" and r["alertas"]
    sel = resultado.alertas.set_index("alerta_id").loc[r["alertas"]]
    assert (sel.canal == "Delivery").all() and (sel.direccion == "caída").all()


def test_ia_caida_no_rompe(resultado):
    def falla(sistema, usuario):
        raise TimeoutError("sin red")
    r = genai.responder("¿Qué miro primero?", resultado.alertas, falla)
    assert r["origen"] == "plantilla" and "IA no disponible" in r["aviso"]
