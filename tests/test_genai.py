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


# ---------------------------------------------------------------- Azure OpenAI
def _sin_variables_ia(monkeypatch):
    for v in ("VIGIA_LLM_PROVIDER", "VIGIA_LLM_MODEL", "AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_API_KEY",
              "AZURE_OPENAI_DEPLOYMENT", "AZURE_OPENAI_API_VERSION"):
        monkeypatch.delenv(v, raising=False)


def _openai_falso(monkeypatch, rechaza_max_tokens=False):
    """Sustituye el paquete openai por uno falso que registra las llamadas."""
    import sys
    import types
    llamadas = {"cliente": None, "chat": []}

    class Completions:
        def create(self, **kw):
            llamadas["chat"].append(kw)
            if rechaza_max_tokens and "max_tokens" in kw:
                raise RuntimeError("Unsupported parameter: 'max_tokens'")
            msg = types.SimpleNamespace(content="respuesta de prueba")
            return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])

    class AzureOpenAI:
        def __init__(self, **kw):
            llamadas["cliente"] = kw
            self.chat = types.SimpleNamespace(completions=Completions())

    monkeypatch.setitem(sys.modules, "openai", types.SimpleNamespace(AzureOpenAI=AzureOpenAI))
    return llamadas


def test_azure_sin_configurar_usa_plantillas(resultado, monkeypatch):
    _sin_variables_ia(monkeypatch)
    monkeypatch.setenv("VIGIA_LLM_PROVIDER", "azure")
    assert genai.crear_llm(resultado.cfg) is None


def test_azure_usa_endpoint_clave_y_despliegue(resultado, monkeypatch):
    _sin_variables_ia(monkeypatch)
    llamadas = _openai_falso(monkeypatch)
    monkeypatch.setenv("VIGIA_LLM_PROVIDER", "azure")
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://ejemplo.openai.azure.com/")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "clave-de-prueba")
    monkeypatch.setenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4o")
    llm = genai.crear_llm(resultado.cfg)
    assert llm("sistema", "usuario") == "respuesta de prueba"
    assert llamadas["cliente"]["azure_endpoint"] == "https://ejemplo.openai.azure.com/"
    assert llamadas["cliente"]["api_key"] == "clave-de-prueba"
    assert llamadas["chat"][0]["model"] == "gpt-4o"
    assert genai.proveedor_y_modelo(resultado.cfg) == ("azure", "gpt-4o")


def test_azure_modelo_de_razonamiento_reintenta_sin_max_tokens(resultado, monkeypatch):
    _sin_variables_ia(monkeypatch)
    llamadas = _openai_falso(monkeypatch, rechaza_max_tokens=True)
    monkeypatch.setenv("VIGIA_LLM_PROVIDER", "azure")
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://ejemplo.openai.azure.com/")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "clave-de-prueba")
    monkeypatch.setenv("AZURE_OPENAI_DEPLOYMENT", "o4-mini")
    llm = genai.crear_llm(resultado.cfg)
    assert llm("sistema", "usuario") == "respuesta de prueba"
    assert "max_completion_tokens" in llamadas["chat"][-1] and "temperature" not in llamadas["chat"][-1]


def test_azure_responses_desde_env_local(resultado, monkeypatch, tmp_path):
    monkeypatch.setattr(genai.os, "environ", genai.os.environ.copy())
    _sin_variables_ia(monkeypatch)
    ruta = tmp_path / ".env.local"
    ruta.write_text("VIGIA_LLM_PROVIDER=azure\nAZURE_OPENAI_DEPLOYMENT=demo\nAZURE_OPENAI_API_KEY=ejemplo\n"
                    "AZURE_OPENAI_ENDPOINT=https://demo.openai.azure.com/openai/responses?api-version=prueba\n")
    genai.cargar_entorno_local(ruta)

    def post(url, ruta, cuerpo, cabeceras):
        assert ruta == "/openai/responses?api-version=prueba"
        assert cuerpo == {"model": "demo", "instructions": "sistema", "input": "pregunta", "store": False}
        assert cabeceras == {"api-key": "ejemplo"}
        return {"status": "completed", "output": [{"type": "message", "content": [
            {"type": "output_text", "text": "respuesta"}]}]}

    monkeypatch.setattr(genai, "_post_azure", post)
    assert genai.crear_llm(resultado.cfg)("sistema", "pregunta") == "respuesta"


def test_claude_indesia_apaga_el_razonamiento_y_da_margen(resultado, monkeypatch):
    """Los Claude 5.5 razonan por defecto: con un tope corto no escribían nada y la web caía a la plantilla."""
    monkeypatch.setattr(genai.os, "environ", genai.os.environ.copy())
    _sin_variables_ia(monkeypatch)
    monkeypatch.setenv("VIGIA_LLM_PROVIDER", "claude-indesia")
    monkeypatch.setenv("ANTHROPIC_ENDPOINT", "https://demo.services.ai.azure.com/anthropic/v1/messages")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "ejemplo")
    cuerpos = []

    def post(url, ruta, cuerpo, cabeceras):
        cuerpos.append(cuerpo)
        return {"stop_reason": "end_turn", "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": "respuesta"}]}

    monkeypatch.setattr(genai, "_post_azure", post)
    esperado = {"claude-sonnet-5-5": {"thinking": {"type": "between_tools"}},
                "claude-haiku-5-5": {"thinking": {"type": "disabled"}},
                "claude-opus-5-5": {"output_config": {"effort": "low"}}}
    for modelo, extra in esperado.items():
        monkeypatch.setenv("VIGIA_LLM_MODEL", modelo)
        assert genai.crear_llm(resultado.cfg)("sistema", "pregunta") == "respuesta"
        c = cuerpos[-1]
        assert c["max_tokens"] == resultado.cfg.genai.max_tokens >= 2000
        assert {k: c[k] for k in extra} == extra and "temperature" not in c

    # Si aun así se corta, no se enseña a medias: la web usa la plantilla
    monkeypatch.setattr(genai, "_post_azure", lambda *a: {"stop_reason": "max_tokens", "content": []})
    r = genai.redactar_alerta(resultado.alertas.iloc[0].to_dict(), genai.crear_llm(resultado.cfg))
    assert r["origen"] == "plantilla"
