"""Điểm nhập API local (FastAPI). Chạy: uvicorn app:app --host 127.0.0.1 --port 8000"""
from src.api.main import app, create_app  # noqa: F401
