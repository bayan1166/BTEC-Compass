"""Small connection pool, never a user-data cache. No runtime DDL."""
from contextlib import contextmanager
from functools import lru_cache
import atexit
import os

from psycopg import Error
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool, PoolTimeout
from backend.safe_diagnostics import database_failure


class WorkflowError(Exception):
    """Safe public error code; never pass database/provider details to the UI."""


@lru_cache(maxsize=1)
def pool():
    url = os.environ.get("DATABASE_URL")
    if not url:
        database_failure(configured=False)
        raise WorkflowError("unavailable")
    result = ConnectionPool(url, min_size=0, max_size=5, timeout=5,
                            check=ConnectionPool.check_connection,
                            kwargs={"row_factory": dict_row, "connect_timeout": 5},
                            open=True)
    atexit.register(result.close)
    return result


@contextmanager
def transaction():
    try:
        with pool().connection() as conn, conn.transaction():
            conn.execute("SET LOCAL statement_timeout = '5s'")
            yield conn
    except (Error, PoolTimeout) as exc:
        database_failure(exc, configured=bool(os.environ.get("DATABASE_URL")))
        raise WorkflowError("unavailable") from None
