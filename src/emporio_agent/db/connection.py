"""Conexão com o PostgreSQL (psycopg 3) com suporte ao tipo vector do pgvector."""

from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from pgvector.psycopg import register_vector

from emporio_agent.config import get_settings


@contextmanager
def get_connection(*, with_vector: bool = True) -> Iterator[psycopg.Connection]:
    conn = psycopg.connect(get_settings().database_url)
    try:
        if with_vector:
            register_vector(conn)
        yield conn
    finally:
        conn.close()
