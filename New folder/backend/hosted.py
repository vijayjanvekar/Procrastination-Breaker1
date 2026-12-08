"""Serve the compiled React app and API from one forwarded port."""
from pathlib import Path

from fastapi.staticfiles import StaticFiles
from main import app

frontend = Path(__file__).resolve().parents[1] / "frontend" / "dist"
app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
