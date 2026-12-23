"""Database engine, sessions and admin commands.

    python -m observatory.db init      migrate to latest, generate the synthetic data if empty
    python -m observatory.db upgrade   run migrations only
    python -m observatory.db seed      regenerate the synthetic data (replaces it; keeps questions)
    python -m observatory.db reset     drop everything, migrate, seed (asks first)
"""
from __future__ import annotations

import argparse
import logging
import sys
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, event, inspect, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from .config import BACKEND_DIR, database_url

log = logging.getLogger("observatory.db")


@lru_cache
def get_engine() -> Engine:
    url = database_url()
    if url.startswith("sqlite"):
        engine = create_engine(url, connect_args={"check_same_thread": False})

        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(conn, _):
            cur = conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")      # SQLite ignores FKs unless asked
            cur.execute("PRAGMA journal_mode=WAL")     # readers don't block the writer
            cur.close()
    else:
        engine = create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=10)
    return engine


@lru_cache
def _factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def reset_engine() -> None:
    """Forget the cached engine (tests switch DATABASE_URL)."""
    if get_engine.cache_info().currsize:
        get_engine().dispose()
    get_engine.cache_clear()
    _factory.cache_clear()


@contextmanager
def session_scope() -> Iterator[Session]:
    """A transaction: commits on success, rolls back on error."""
    s = _factory()()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def _alembic_config():
    from alembic.config import Config
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.attributes["configure_logger"] = False   # keep the app's logging setup
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", database_url().replace("%", "%%"))
    return cfg


def upgrade() -> None:
    from alembic import command
    command.upgrade(_alembic_config(), "head")


def is_ready() -> bool:
    """True when migrations have been applied."""
    return inspect(get_engine()).has_table("alembic_version")


def init() -> None:
    from .orm import Product
    from .seed import seed

    upgrade()
    with session_scope() as s:
        empty = s.scalar(select(Product.id).limit(1)) is None
    if empty:
        counts = seed()
        log.info("Generated synthetic data: %s", ", ".join(f"{v} {k}" for k, v in counts.items()))
    else:
        log.info("Database already has data; not seeding")


def drop_all() -> None:
    from .orm import Base
    Base.metadata.drop_all(get_engine())
    with get_engine().begin() as conn:
        conn.exec_driver_sql("DROP TABLE IF EXISTS alembic_version")


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    log.setLevel(logging.INFO)
    logging.getLogger("alembic.runtime.migration").setLevel(logging.INFO)  # "Running upgrade ..." lines
    p = argparse.ArgumentParser(prog="python -m observatory.db")
    p.add_argument("command", choices=["init", "upgrade", "seed", "reset"])
    p.add_argument("--yes", action="store_true", help="don't ask before reset")
    a = p.parse_args(argv)

    safe_url = get_engine().url.render_as_string(hide_password=True)
    log.info("Database: %s", safe_url)
    if a.command == "init":
        init()
    elif a.command == "upgrade":
        upgrade()
    elif a.command == "seed":
        from .seed import seed
        upgrade()
        print(seed())
    elif a.command == "reset":
        if not a.yes and input(f"Delete ALL data in {safe_url}? Type 'reset' to confirm: ").strip() != "reset":
            sys.exit("Cancelled.")
        drop_all()
        init()
    log.info("Done")


if __name__ == "__main__":
    main()
