"""The test database: its own database on the compose server, never `cloudnova`.

`TEST_DATABASE_URL` names it; the default is `cloudnova_test` on `localhost`. The
database is created when it does not exist, through the server's maintenance
database with the same user. If the server cannot be reached the tests fail; they
do not skip.
"""

import os
from functools import cache

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

DEFAULT_TEST_DATABASE_URL = (
    "postgresql://cloudnova:cloudnova@localhost:5432/cloudnova_test"
)
PROTECTED_DATABASES = {"cloudnova", "postgres", "template0", "template1"}


@cache
def ensure_test_database() -> str:
    """Create the test database if it is missing; return its URL."""
    named = os.environ.get("TEST_DATABASE_URL")  # noqa: TID251 (named by the ticket)
    url = named or DEFAULT_TEST_DATABASE_URL
    name = conninfo_to_dict(url)["dbname"]
    assert isinstance(name, str)
    assert name not in PROTECTED_DATABASES, f"{name} is not a test database"
    with psycopg.connect(
        make_conninfo(url, dbname="postgres"), autocommit=True
    ) as conn:
        exists = conn.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (name,)
        ).fetchone()
        if exists is None:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    return url


def clean_database() -> str:
    """Leave the test database with no tables of ours; return its URL."""
    url = ensure_test_database()
    with psycopg.connect(url) as conn:
        conn.execute("DROP TABLE IF EXISTS invoices, rejects")
    return url


def drop_vector_extension(url: str) -> None:
    """Remove the `vector` extension, as in a database that was never ingested."""
    with psycopg.connect(url) as conn:
        conn.execute("DROP EXTENSION IF EXISTS vector CASCADE")


# Connection strings the driver cannot use; each hides the text "s3cr3t".
UNPARSEABLE_URLS = [
    "u:s3cr3t",
    "host=127.0.0.1 password='s3cr3t",
    "postgresql://u:s3cr3t@127.0.0.1:1/db?nonsense=s3cr3t",
]
