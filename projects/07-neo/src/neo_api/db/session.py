"""Lazy database engine and session factory configuration."""

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


def build_session_factory(database_url: str | None = None) -> sessionmaker:
    """Build a session factory; no connection is opened until a session is used."""
    url = database_url or os.getenv("NEO_DATABASE_URL")
    if not url:
        raise RuntimeError("NEO_DATABASE_URL is required to configure persistence")
    engine = create_engine(url, pool_pre_ping=True, future=True)
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
