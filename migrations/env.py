"""Alembic environment: migrates the database named by DATABASE_URL."""
from alembic import context
from sqlalchemy import create_engine

from app.db import database_url
from app.tables import metadata

# Tests pass the URL in; otherwise it comes from DATABASE_URL.
url = database_url(context.config.attributes.get("url"))

if context.is_offline_mode():
    context.configure(url=url, target_metadata=metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(url)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()
