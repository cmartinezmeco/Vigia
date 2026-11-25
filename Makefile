.PHONY: instalar detectar servir test todo
instalar:
	pip install -e ".[dev]"
detectar:
	vigia detectar
servir:
	vigia servir
test:
	pytest -q
todo: detectar test
