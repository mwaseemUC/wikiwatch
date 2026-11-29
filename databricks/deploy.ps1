# Upload WikiWatch code to the Databricks workspace (run from the project folder, after `databricks auth login`).
#   powershell -ExecutionPolicy Bypass -File databricks\deploy.ps1
# Notebooks (files starting with "# Databricks notebook source") become notebooks; other files become workspace files.
$ErrorActionPreference = "Stop"
$ws = "/Workspace/Shared/wikiwatch"

Get-ChildItem -Path . -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force
# remove a stray __pycache__ from an earlier upload; "doesn't exist" is fine
$ErrorActionPreference = "Continue"
databricks workspace delete "$ws/__pycache__" --recursive 2>&1 | Out-Null
$ErrorActionPreference = "Stop"
databricks workspace mkdirs $ws
databricks workspace import-dir databricks $ws --overwrite
databricks workspace import "$ws/collector.py" --file collector.py --format AUTO --overwrite
databricks workspace mkdirs "$ws/atlas"
databricks workspace import "$ws/atlas/load_atlas.py" --file atlas/load_atlas.py --format AUTO --overwrite
databricks workspace import "$ws/atlas/search_index.json" --file atlas/search_index.json --format AUTO --overwrite
# Spark SQL query files for 07_queries (as plain workspace files)
databricks workspace mkdirs "$ws/queries"
Get-ChildItem queries -Filter *.sql | ForEach-Object {
  databricks workspace import "$ws/queries/$($_.Name)" --file $_.FullName --format AUTO --overwrite
}

Write-Host "Workspace now holds:"
databricks workspace list $ws
