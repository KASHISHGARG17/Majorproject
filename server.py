"""
Vercel entrypoint for FastAPI.

Vercel expects a module (like `server.py`) that exports a FastAPI `app` instance.
"""

from app.main import app

