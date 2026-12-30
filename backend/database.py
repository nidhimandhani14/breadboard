from sqlalchemy import make_url
from sqlmodel import create_engine, SQLModel, Session

from config import DATABASE_URL

def make_engine(url: str):
    """Connects to PostgreSQL (or SQLite, which only the quick tests use)."""
    url = make_url(url)
    options = {}
    if url.drivername in ("postgres", "postgresql"):
        url = url.set(drivername="postgresql+psycopg")
    if url.get_backend_name() == "postgresql":
        # Neon's pooled connection can switch servers between transactions,
        # so statements prepared on one server must not be reused.
        options["connect_args"] = {"prepare_threshold": None, "connect_timeout": 15}
    return create_engine(
        url,
        pool_pre_ping=True,    # Neon sleeps when idle: test each connection, replace dead ones
        hide_parameters=True,  # keeps users' data out of error logs
        **options,
    )

# Single database engine shared across the entire app
engine = make_engine(DATABASE_URL)

def create_db():
    """Creates all tables on startup."""
    SQLModel.metadata.create_all(engine)

def get_session():
    """
    Yields a database session for each request.
    Automatically closes when request is done.
    """
    with Session(engine) as session:
        yield session
