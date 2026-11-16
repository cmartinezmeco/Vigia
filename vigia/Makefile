.PHONY: instalar datos ejecutar app test todo
instalar:
	pip install -e ".[app,dev]"
datos:
	vigia generar
ejecutar:
	vigia ejecutar
app:
	vigia app
test:
	pytest -q
todo: datos ejecutar test
