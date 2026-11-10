"""Idempotent deploy-time migration runner.

Runs `alembic upgrade head`. If the database pre-dates Alembic (tables created
by `Base.metadata.create_all` on first boot) the schema is stamped at head so
the first upgrade does not try to re-create existing tables.

Usage:  python -m scripts.migrate   (from src/backend, or inside the container)
"""

import asyncio
import logging
import os

from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import settings

logger = logging.getLogger("rantchit.migrate")
logging.basicConfig(level=logging.INFO, format="%(levelname)s [%(name)s] %(message)s")

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.normpath(os.path.join(HERE, "..", "alembic.ini"))


async def _inspect_tables() -> set[str]:
    engine = create_async_engine(settings.DATABASE_URL)
    try:
        async with engine.connect() as conn:
            result = await conn.execute(
                text(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema = 'public' "
                    "AND table_name IN ('rooms', 'alembic_version')"
                )
            )
            return {row[0] for row in result}
    finally:
        await engine.dispose()


def main() -> None:
    tables: set[str] = set()
    try:
        tables = asyncio.run(_inspect_tables())
    except Exception as exc:  # non-Postgres (e.g. local SQLite) or DB down
        logger.warning(f"Could not inspect schema (continuing with upgrade): {exc}")

    cfg = Config(CONFIG_PATH)
    if "rooms" in tables and "alembic_version" not in tables:
        logger.info("Legacy schema detected; stamping alembic_version at head")
        command.stamp(cfg, "head")
        return

    logger.info("Applying migrations to head")
    command.upgrade(cfg, "head")
    logger.info("Migrations complete")


if __name__ == "__main__":
    main()
