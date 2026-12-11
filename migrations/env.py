from alembic import context
from backend.app.db import engine, Base
from backend.app import models

with engine().connect() as conn:
    context.configure(connection=conn, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
