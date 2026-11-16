import warnings

import pytest

from vigia import pipeline, synth
from vigia.config import cargar_config

warnings.filterwarnings("ignore", category=RuntimeWarning)


@pytest.fixture(scope="session")
def datos(tmp_path_factory):
    d = tmp_path_factory.mktemp("datos")
    return synth.generar(d, semilla=3, n_restaurantes=24), d


@pytest.fixture(scope="session")
def resultado(datos):
    _, d = datos
    cfg = cargar_config(datos={"dir": str(d)})
    return pipeline.ejecutar(cfg, verbose=False)
