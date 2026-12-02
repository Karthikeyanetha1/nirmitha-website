"""Production server. Run with:  python serve.py

Uses Waitress, a production-grade server that works on Windows, Linux and macOS.
Settings come from the .env file (see .env.example) or environment variables.
"""
import os

import envfile  # noqa: F401

try:
    from waitress import serve
except ImportError:
    raise SystemExit("Waitress is not installed. Run:  pip install -r requirements.txt")

from app import app

host = os.getenv("NIRMITHA_HOST", "127.0.0.1")
port = int(os.getenv("PORT", "8000"))
print(f"Nirmitha website running at http://{host}:{port}  (press Ctrl+C to stop)")
serve(app, host=host, port=port, threads=6, max_request_body_size=60 * 1024 * 1024,
      url_scheme="https" if os.getenv("NIRMITHA_HTTPS") == "1" else "http")
