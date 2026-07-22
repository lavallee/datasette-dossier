#!/usr/bin/env bash
set -euo pipefail

repo_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_dir"

uv sync --locked
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv build
uv run python - <<'PY'
from pathlib import Path
import zipfile

wheel = max(Path("dist").glob("*.whl"), key=lambda path: path.stat().st_mtime_ns)
with zipfile.ZipFile(wheel) as archive:
    names = set(archive.namelist())
required = {
    "datasette_dossier/templates/dossier/profile.html",
    "datasette_dossier/static/dossier.css",
}
missing = sorted(required - names)
if missing:
    raise SystemExit(f"wheel is missing package assets: {missing}")
print(f"verified wheel assets in {wheel}")
PY
git diff --check
