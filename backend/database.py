from sqlmodel import create_engine, SQLModel, Session

from config import DATABASE_URL

# Single database engine shared across the entire app
engine = create_engine(DATABASE_URL, echo=False)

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
