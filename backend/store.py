import json
import sqlite3
from contextlib import closing, contextmanager

from . import config


@contextmanager
def database():
    config.DATA.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(config.DATA / "studio.sqlite3", timeout=5)) as db, db:
        db.row_factory = sqlite3.Row
        yield db


def init():
    with database() as db:
        db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS profiles(id TEXT PRIMARY KEY, name TEXT NOT NULL, data BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS history(id TEXT PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP,
        fen TEXT NOT NULL, settings TEXT NOT NULL, result TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS settings(id INTEGER PRIMARY KEY, data TEXT NOT NULL);
        """)


def settings():
    with database() as db:
        row = db.execute("SELECT data FROM settings WHERE id=1").fetchone()
    values = json.loads(row[0]) if row else config.defaults().model_dump()
    return config.Settings(**{k: min(v, config.limits()[k]) for k, v in values.items()})
