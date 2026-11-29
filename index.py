"""Vercel ASGI entrypoint for the FastAPI project."""

from api.main import app

__all__ = ["app"]
