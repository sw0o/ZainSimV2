from alembic import context

from zainsim import models  # noqa: F401
from zainsim.db import Base, make_engine

target_metadata = Base.metadata


def run():
    eng = make_engine()
    with eng.connect() as con:
        context.configure(connection=con, target_metadata=target_metadata, render_as_batch=True)
        with context.begin_transaction():
            context.run_migrations()


run()
