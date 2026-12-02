"""Loads settings from a file named .env in the project folder (if present).

Lines look like  NAME=value . Lines starting with # are ignored. Real environment variables win.
Import this before anything that reads settings.
"""
import os
import pathlib

_f = pathlib.Path(__file__).resolve().parent / ".env"
if _f.exists():
    for line in _f.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
