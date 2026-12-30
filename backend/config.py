"""All settings live here. Values come from backend/.env or real environment variables."""
import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR  = Path(__file__).resolve().parent
FRONTEND_DIR = BACKEND_DIR.parent / "frontend"

# Real environment variables win over .env, so hosting and tests can override it
load_dotenv(BACKEND_DIR / ".env")

SECRET_KEY = os.getenv("SECRET_KEY", "")
if len(SECRET_KEY) < 32:
    # Refuse to start rather than run with a weak or missing secret
    raise RuntimeError(
        "SECRET_KEY is missing or shorter than 32 characters. "
        "Copy backend/.env.example to backend/.env and follow the instructions in it."
    )

# An absolute path, so it doesn't matter which folder the server is started from
DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{(BACKEND_DIR / 'expenses.db').as_posix()}"

ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()]
