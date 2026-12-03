from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from app.config import settings


def make_pool() -> AsyncConnectionPool:
    """Unopened pool; open it with `async with make_pool() as pool`."""
    return AsyncConnectionPool(settings.database_url, kwargs={"row_factory": dict_row}, open=False)
