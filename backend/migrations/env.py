"""Runs the database changes. Used by: alembic upgrade head"""
from alembic import context
from sqlmodel import SQLModel

import models  # noqa: F401  (registers the tables)
from config import MIGRATION_DATABASE_URL
from database import make_engine

engine = make_engine(MIGRATION_DATABASE_URL)
with engine.connect() as connection:
    context.configure(
        connection=connection,
        target_metadata=SQLModel.metadata,
        compare_type=True,
        render_as_batch=connection.dialect.name == "sqlite",  # SQLite can't change columns in place
    )
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
