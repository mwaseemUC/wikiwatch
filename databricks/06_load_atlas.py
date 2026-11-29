# Databricks notebook source
# MAGIC %md
# MAGIC # WikiWatch 06: load the hot slice into MongoDB Atlas
# MAGIC Runs `atlas/load_atlas.py` (the same script used from the laptop) on `exports/flagged_pages`.
# MAGIC The loader's connection string comes from the Databricks secret `wikiwatch / atlas_uri` (read-write loader user).
# MAGIC If Atlas is not reachable from Free Edition, this task fails with a clear message and the rest of the job is
# MAGIC unaffected; load from the laptop instead (README, Step 5).

# COMMAND ----------

# MAGIC %pip install "pymongo>=4.7" --quiet

# COMMAND ----------

import os
import subprocess
import sys

VOL = "/Volumes/workspace/wikiwatch"
LOADER = os.path.join(os.getcwd(), "atlas", "load_atlas.py")
assert os.path.exists(LOADER), f"{LOADER} not found: run databricks/deploy.ps1"

try:
    uri = dbutils.secrets.get("wikiwatch", "atlas_uri")
except Exception as e:  # noqa: BLE001
    raise RuntimeError("Secret wikiwatch/atlas_uri is missing. Create it (README, Cloud setup, step B4).") from e

r = subprocess.run([sys.executable, LOADER, "--dir", f"{VOL}/exports/flagged_pages"],
                   env=dict(os.environ, ATLAS_URI=uri), capture_output=True, text=True)
print(r.stdout[-5000:])
if r.returncode != 0:
    print(r.stderr[-3000:].replace(uri, "<ATLAS_URI>"))
    raise RuntimeError("Atlas load failed (see above). If it is a network timeout, Free Edition cannot reach Atlas: "
                       "load from the laptop with `python atlas/load_atlas.py --dir <downloaded export>`.")
