"""All settings live here. Values come from backend/.env or real environment variables."""
import os
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv

BACKEND_DIR  = Path(__file__).resolve().parent
FRONTEND_DIR = BACKEND_DIR.parent / "frontend"

# Real environment variables win over .env, so hosting and tests can override it
load_dotenv(BACKEND_DIR / ".env")

# Render sets RENDER=true by itself
ONLINE = os.getenv("RENDER") == "true"

SECRET_KEY = os.getenv("SECRET_KEY", "")
if len(SECRET_KEY) < 32:
    # Refuse to start rather than run with a weak or missing secret
    raise RuntimeError(
        "SECRET_KEY is missing or shorter than 32 characters. "
        "Copy backend/.env.example to backend/.env and follow the instructions in it."
    )

DATABASE_URL = os.getenv("DATABASE_URL", "")
if not DATABASE_URL:
    # Refuse to start rather than save data somewhere it could be lost
    raise RuntimeError("DATABASE_URL is missing. Add it to backend/.env (see .env.example).")

# Migrations need Neon's direct connection. Other databases have only one address.
MIGRATION_DATABASE_URL = os.getenv("DATABASE_URL_UNPOOLED") or DATABASE_URL

def _database_identity(url: str):
    parts = urlsplit(url)
    return (parts.hostname or "").replace("-pooler", ""), parts.path

if _database_identity(DATABASE_URL) != _database_identity(MIGRATION_DATABASE_URL):
    # E.g. one from dev and one from production: migrations would change the wrong database
    raise RuntimeError("DATABASE_URL and DATABASE_URL_UNPOOLED point to different databases.")

# The one account that can create invite codes in the app. Empty means nobody can.
OWNER_EMAIL = os.getenv("OWNER_EMAIL", "").strip().lower()

ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()]
