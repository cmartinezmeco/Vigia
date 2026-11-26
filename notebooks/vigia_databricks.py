# Databricks notebook source
# MAGIC %md
# MAGIC # Vigía en Databricks
# MAGIC
# MAGIC Reproduce en la plataforma la entrega que generamos en local: instala `vigia`, lee los datos del volumen,
# MAGIC genera `anomalias.csv`, lo valida con el validador del reto y enseña las primeras alertas.
# MAGIC
# MAGIC - **Sin lógica propia:** cada paso llama a `vigia` (`python -m vigia.cli`) o al validador del reto.
# MAGIC - **Rutas como parámetro** (arriba, en los widgets). No hace falta ninguna clave: la detección no usa IA generativa.
# MAGIC - **La web no se monta aquí:** para verla, `vigia servir` en local.
# MAGIC
# MAGIC Cómo usarlo: clona el repositorio en un Git folder del workspace (o sube un .zip del repositorio al
# MAGIC volumen y pon su ruta en el widget 0), rellena los widgets y ejecuta todo (*Run all*). Con XGBoost tarda unos
# MAGIC dos minutos en un clúster pequeño; con «sin_modelo = sí», unos segundos.

# COMMAND ----------

dbutils.widgets.text("zip_repo", "", "0. Repositorio en .zip (opcional: ruta en el volumen)")
dbutils.widgets.text("ruta_repo", "/Workspace/Users/<usuario>/Restaurant-Brands-Europe", "1. Repositorio (Git folder)")
dbutils.widgets.text("ruta_datos", "/Volumes/<catalogo>/raw_sch/raw_vol/datos_reto", "2. Datos del reto (volumen)")
dbutils.widgets.text("ruta_salida", "/Volumes/<catalogo>/raw_sch/raw_vol/uploads/vigia_salida", "3. Carpeta de salida")
dbutils.widgets.text("ruta_validador", "", "4. Validador (vacío: el del volumen)")
dbutils.widgets.dropdown("instalar", "sí", ["sí", "no"], "5. Instalar el paquete")
dbutils.widgets.dropdown("sin_modelo", "no", ["no", "sí"], "6. Sin XGBoost (más rápido)")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Instalar el paquete
# MAGIC Instalación editable desde el repositorio: `vigia` lee `config/` del propio repo. Si se indica un .zip, se
# MAGIC descomprime primero en el disco del clúster. Después se reinicia Python para que el paquete quede disponible.

# COMMAND ----------

import subprocess
import sys
import zipfile
from pathlib import Path

ZIP_DESTINO = Path("/tmp/vigia_repo")
if dbutils.widgets.get("zip_repo"):
    if not (ZIP_DESTINO / "pyproject.toml").is_file():
        zipfile.ZipFile(dbutils.widgets.get("zip_repo")).extractall(ZIP_DESTINO)
    repo = ZIP_DESTINO
else:
    repo = Path(dbutils.widgets.get("ruta_repo"))
print("repositorio:", repo)
if dbutils.widgets.get("instalar") == "sí":
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-e", str(repo)], check=True)
    dbutils.library.restartPython()

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Generar `anomalias.csv`
# MAGIC `vigia -c config/rbe.yaml detectar` con los datos del volumen. Escribe en la carpeta de salida la entrega
# MAGIC (`anomalias.csv`), los avisos de días compartidos y los ficheros de la web.

# COMMAND ----------

import subprocess
import sys
from pathlib import Path

repo = Path("/tmp/vigia_repo") if dbutils.widgets.get("zip_repo") else Path(dbutils.widgets.get("ruta_repo"))
datos = Path(dbutils.widgets.get("ruta_datos"))
salida = Path(dbutils.widgets.get("ruta_salida"))
for nombre, ruta in (("ruta_repo", repo / "config" / "rbe.yaml"), ("ruta_datos", datos / "ventas_diarias.csv")):
    if not ruta.is_file():
        raise FileNotFoundError(f"Revisa el widget {nombre}: no se encuentra {ruta}")
salida.mkdir(parents=True, exist_ok=True)

orden = [sys.executable, "-m", "vigia.cli", "-c", str(repo / "config" / "rbe.yaml"), "detectar",
         "--datos", str(datos), "--salida", str(salida)]
if dbutils.widgets.get("sin_modelo") == "sí":
    orden.append("--sin-modelo")
print(" ".join(orden[2:]))
subprocess.run(orden, cwd=repo, check=True)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Validar la entrega
# MAGIC Con el validador que reparte el reto (`validar_entrega.py`, junto a los datos). Termina en «ENTREGA VÁLIDA».

# COMMAND ----------

import hashlib

entrega = salida / "anomalias.csv"
validador = Path(dbutils.widgets.get("ruta_validador") or datos / "validar_entrega.py")
if not validador.is_file():
    raise FileNotFoundError(f"No se encuentra el validador en {validador}: indícalo en el widget ruta_validador")
r = subprocess.run([sys.executable, str(validador), str(entrega)], capture_output=True, text=True)
print(r.stdout[-2000:], r.stderr[-2000:])
if r.returncode != 0:
    raise RuntimeError("La entrega no pasa la validación")
# Huella del fichero: debe coincidir con la de `vigia -c config/rbe.yaml detectar` en local con los mismos datos
print("sha256", hashlib.sha256(entrega.read_bytes()).hexdigest(), entrega)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Las primeras alertas
# MAGIC Ordenadas como en la entrega (por `score`), con el impacto y la explicación para negocio.

# COMMAND ----------

import pandas as pd

alertas = pd.read_csv(entrega)
print(f"{len(alertas):,} alertas · {(alertas.tipo == 'caida').sum():,} caídas · {(alertas.tipo == 'subida').sum():,} subidas")
display(alertas.groupby(["canal", "tipo"]).size().rename("alertas").reset_index())
columnas = ["restaurante_id", "canal", "fecha", "tipo", "score", "impacto_estimado_eur", "explicacion", "recomendacion"]
display(alertas[[c for c in columnas if c in alertas.columns]].head(20))
