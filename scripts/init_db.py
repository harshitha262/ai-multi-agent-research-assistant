"""
Standalone script to initialize the database schema without starting the
full FastAPI server. Useful for first-time setup or CI pipelines.

Usage:
    python scripts/init_db.py
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.database.db import init_db  # noqa: E402

if __name__ == "__main__":
    init_db()
    print("Database initialized successfully.")
