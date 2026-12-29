from pathlib import Path

# Single source of the application version: the VERSION file at the repo root.
VERSION = Path(__file__).resolve().parents[1].joinpath("VERSION").read_text(encoding="utf-8").strip()
