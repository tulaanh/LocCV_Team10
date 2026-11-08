from alembic import context

from backend.config import Settings
from backend.database import Base, make_database
from backend import models  # noqa: F401

config = context.config
url = Settings().database_url
target_metadata = Base.metadata

if context.is_offline_mode():
    context.configure(url=url.replace("postgresql://", "postgresql+psycopg://", 1), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine, _ = make_database(url)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()
