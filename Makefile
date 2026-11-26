# Vigía · flujo reproducible desde un clon limpio (ver «Reproducir desde cero» en el README).
# Necesita los tres CSV del reto en data/rbe/ (no están en el repositorio). Sin make (Windows): python scripts/reproducir.py
PY ?= python
DATOS ?= data/rbe

.PHONY: todo instalar comprobar detectar validar hoy evaluar banco test servir

## todo: instala, comprueba los datos, detecta (también lo que lee la web), valida anomalias.csv y pasa las pruebas
todo: instalar comprobar detectar validar test
	@echo "Listo: outputs/anomalias.csv validado y outputs/vigia_app.html para abrir. Para la web con IA: make servir"

## instalar: dependencias con las versiones probadas y el paquete vigia en modo editable
instalar:
	$(PY) -m pip install -r requirements.txt
	$(PY) -m pip install -e . --no-deps

## comprobar: que estén ventas_diarias.csv, restaurantes.csv y calendario.csv en data/rbe/
comprobar:
	$(PY) scripts/reproducir.py --solo-comprobar --datos $(DATOS)

## detectar: anomalías del reto con XGBoost -> outputs/anomalias.csv, outputs/vigia_app.html y outputs/rbe/ (3-4 min)
detectar:
	vigia detectar --datos $(DATOS)

## validar: el validador oficial del reto sobre la entrega (termina en «ENTREGA VÁLIDA»)
validar:
	$(PY) $(DATOS)/validar_entrega.py outputs/anomalias.csv

## hoy: simulación del cierre día a día, solo para backtesting -> outputs/simulacion/ (menos de 1 min)
hoy:
	vigia hoy

## evaluar: validación temporal del detector (último año como prueba) -> outputs/evaluacion.json
## Tras cambiar umbrales, variables o el modelo; no hace falta para la entrega.
evaluar:
	vigia evaluar

## banco: anomalías inyectadas con las métricas del reto (semilla 7) -> outputs/rbe/banco.json
banco:
	vigia banco --datos $(DATOS)

## test: las pruebas (las de navegador necesitan Playwright: pip install playwright && playwright install chromium)
test:
	$(PY) -m pytest -q

## servir: la aplicación en http://localhost:8000 (con IA si .env.local está configurado)
servir:
	vigia servir
