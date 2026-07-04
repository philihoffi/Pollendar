import json
import logging
import os
from datetime import datetime

import asyncpg

from src.utils.helpers import TZ

logger = logging.getLogger(__name__)

_pool: asyncpg.Pool | None = None

SQL_CREATE_TABLES = """
CREATE TABLE IF NOT EXISTS config (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS polls (
    message_id           BIGINT PRIMARY KEY,
    channel_id           BIGINT NOT NULL,
    title                TEXT NOT NULL,
    options              JSONB NOT NULL,
    duration_hours       INT NOT NULL,
    event_duration_hours INT NOT NULL DEFAULT 1,
    finalized            BOOLEAN NOT NULL DEFAULT FALSE,
    runoff               BOOLEAN NOT NULL DEFAULT FALSE,
    runoff_parent        BIGINT,
    created_at           TIMESTAMPTZ NOT NULL
);
"""

# ── Config SQL ──────────────────────────────────────────────────────────────
_SQL_SELECT_CONFIG = "SELECT key, value FROM config"
_SQL_DELETE_CONFIG = "DELETE FROM config"
_SQL_INSERT_CONFIG = "INSERT INTO config (key, value) VALUES ($1, $2)"
_SQL_SELECT_CONFIG_KEY = "SELECT value FROM config WHERE key = $1"
_SQL_DELETE_CONFIG_KEY = "DELETE FROM config WHERE key = $1"
_SQL_UPSERT_CONFIG = (
    "INSERT INTO config (key, value) VALUES ($1, $2) "
    "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value"
)

# ── Polls SQL ──────────────────────────────────────────────────────────────
_SQL_SELECT_ALL_POLLS = "SELECT * FROM polls ORDER BY created_at"
_SQL_SELECT_UNFINALIZED_POLLS = (
    "SELECT * FROM polls WHERE finalized = FALSE ORDER BY created_at"
)
_SQL_DELETE_ALL_POLLS = "DELETE FROM polls"
_SQL_INSERT_POLL = """INSERT INTO polls
    (message_id, channel_id, title, options, duration_hours,
     event_duration_hours, finalized, runoff, runoff_parent, created_at)
    VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)"""
_SQL_UPDATE_POLL_FINALIZED = "UPDATE polls SET finalized = TRUE WHERE message_id = $1"


async def init_pool(dsn: str | None = None) -> asyncpg.Pool:
    global _pool
    if _pool is not None:
        return _pool
    dsn = dsn or os.environ.get("DATABASE_URL")
    if not dsn:
        raise RuntimeError(
            "DATABASE_URL is not set. "
            "Set the environment variable DATABASE_URL, e.g. "
            "postgresql://user:password@host:5432/dbname"
        )
    try:
        _pool = await asyncpg.create_pool(dsn, min_size=1, max_size=5)
    except (OSError, asyncpg.InvalidPasswordError, asyncpg.InvalidCatalogNameError) as e:
        raise RuntimeError(f"Failed to connect to database: {e}") from e
    async with _pool.acquire() as conn:
        await conn.execute(SQL_CREATE_TABLES)
    logger.info("Database pool initialised")
    return _pool


async def close_pool():
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None
        logger.info("Database pool closed")


def set_pool(pool: asyncpg.Pool | None):
    global _pool
    _pool = pool


async def _get_pool() -> asyncpg.Pool:
    if _pool is None:
        return await init_pool()
    return _pool


async def load_config() -> dict:
    pool = await _get_pool()
    rows = await pool.fetch(_SQL_SELECT_CONFIG)
    return {r["key"]: json.loads(r["value"]) for r in rows}


async def save_config(data: dict):
    pool = await _get_pool()
    async with pool.acquire() as conn:
        await conn.execute(_SQL_DELETE_CONFIG)
        for key, value in data.items():
            await conn.execute(_SQL_INSERT_CONFIG, key, json.dumps(value))


async def get_summary_channel_id() -> int | None:
    pool = await _get_pool()
    row = await pool.fetchrow(_SQL_SELECT_CONFIG_KEY, "summary_channel_id")
    if row is None:
        return None
    return json.loads(row["value"])


async def set_summary_channel_id(channel_id: int | None):
    pool = await _get_pool()
    if channel_id is None:
        await pool.execute(_SQL_DELETE_CONFIG_KEY, "summary_channel_id")
    else:
        await pool.execute(_SQL_UPSERT_CONFIG, "summary_channel_id", json.dumps(channel_id))


async def get_all_polls() -> list[dict]:
    pool = await _get_pool()
    rows = await pool.fetch(_SQL_SELECT_ALL_POLLS)
    return [_row_to_poll(r) for r in rows]


async def save_polls(polls: list[dict]):
    pool = await _get_pool()
    async with pool.acquire() as conn:
        await conn.execute(_SQL_DELETE_ALL_POLLS)
        if not polls:
            return
        await conn.executemany(
            _SQL_INSERT_POLL,
            [
                (
                    p["message_id"], p["channel_id"], p["title"],
                    json.dumps(p["options"]), p["duration_hours"],
                    p.get("event_duration_hours", 1), p.get("finalized", False),
                    p.get("runoff", False), p.get("runoff_parent"),
                    _parse_dt(p["created_at"]),
                )
                for p in polls
            ],
        )


async def add_poll_entry(
    message_id: int,
    channel_id: int,
    title: str,
    options: list[str],
    duration_hours: int,
    event_duration_hours: int = 1,
    runoff: bool = False,
    runoff_parent: int | None = None,
):
    pool = await _get_pool()
    await pool.execute(
        _SQL_INSERT_POLL,
        message_id, channel_id, title, json.dumps(options),
        duration_hours, event_duration_hours, False,
        runoff, runoff_parent, datetime.now(TZ),
    )


async def mark_poll_finalized(message_id: int):
    pool = await _get_pool()
    await pool.execute(_SQL_UPDATE_POLL_FINALIZED, message_id)


async def get_unfinalized_polls() -> list[dict]:
    pool = await _get_pool()
    rows = await pool.fetch(_SQL_SELECT_UNFINALIZED_POLLS)
    return [_row_to_poll(r) for r in rows]


def _row_to_poll(row: asyncpg.Record) -> dict:
    raw_opts = row["options"]
    return {
        "message_id": row["message_id"],
        "channel_id": row["channel_id"],
        "title": row["title"],
        "options": json.loads(raw_opts) if isinstance(raw_opts, str) else raw_opts,
        "duration_hours": row["duration_hours"],
        "event_duration_hours": row["event_duration_hours"],
        "finalized": row["finalized"],
        "runoff": row["runoff"],
        "runoff_parent": row["runoff_parent"],
        "created_at": row["created_at"].isoformat() if isinstance(row["created_at"], datetime) else row["created_at"],
    }


def _parse_dt(val: str | datetime) -> datetime:
    if isinstance(val, datetime):
        return val
    return datetime.fromisoformat(val)
