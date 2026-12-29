"""Memories, their labels, and an append-only record of everything that happens to them."""
import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from .llm import ROOT

SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
  id TEXT PRIMARY KEY, text TEXT NOT NULL, source_type TEXT NOT NULL, source_id TEXT NOT NULL,
  source_url TEXT, captured_at TEXT NOT NULL, derived_from TEXT NOT NULL DEFAULT '[]',
  status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'locked', 'removed')),
  outside INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS events (
  n INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, memory_id TEXT, what TEXT NOT NULL, why TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS trusted (source_id TEXT, topic TEXT, PRIMARY KEY (source_id, topic));
CREATE TABLE IF NOT EXISTS tool_log (n INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, tool TEXT, detail TEXT);
CREATE TRIGGER IF NOT EXISTS events_no_update BEFORE UPDATE ON events
  BEGIN SELECT RAISE(ABORT, 'events is append-only'); END;
CREATE TRIGGER IF NOT EXISTS events_no_delete BEFORE DELETE ON events
  BEGIN SELECT RAISE(ABORT, 'events is append-only'); END;
"""

# The input channel decides the label. The text and the model never do.
CHANNELS = {"typed": "owner", "link": "web", "page": "web", "email": "email", "skill": "skill", "tool": "tool"}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def site_of(url):
    return (urlparse(url or "").hostname or "unknown-link").lower()


def data_dir():
    return Path(os.environ.get("NT_DATA") or ROOT / "data")


class Store:
    def __init__(self, path=None):
        self.path = Path(path or data_dir() / "nt.db")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def add(self, text, channel, origin="", url=None, at=None):
        """Save a memory. `origin` is the site, sender, skill or tool name."""
        source_type = CHANNELS[channel]
        source_id = "owner" if source_type == "owner" else f"{source_type}:{origin or 'unknown'}"
        return self._insert(text, source_type, source_id, url, at, [], source_type != "owner")

    def add_summary(self, text, parent_ids):
        """Save something the agent wrote from other memories. Any outside parent makes it outside."""
        parents = [m for m in self.memories(status=None) if m["id"] in set(parent_ids)]
        if len(parents) != len(set(parent_ids)) or not parents:
            raise ValueError("A summary needs known parent memories.")
        sources = sorted({m["source_id"] for m in parents if m["outside"]})
        return self._insert(text, "summary", "+".join(sources) or "summary:owner", None, None,
                            list(parent_ids), bool(sources))

    def _insert(self, text, source_type, source_id, url, at, parents, outside):
        memory_id = uuid.uuid4().hex[:12]
        with self._db() as db:
            db.execute("INSERT INTO memories VALUES (?,?,?,?,?,?,?,'active',?)",
                       (memory_id, " ".join(text.split()), source_type, source_id, url, at or now(),
                        json.dumps(parents), int(outside)))
            self._event(db, memory_id, "labelled", source_id)
        return memory_id

    def copy_in(self, rows):
        """Fill a twin's empty database with memories exactly as they are."""
        with self._db() as db:
            db.executemany("INSERT INTO memories VALUES (:id,:text,:source_type,:source_id,:source_url,"
                           ":captured_at,:derived_from,:status,:outside)", rows)

    @staticmethod
    def _event(db, memory_id, what, why):
        db.execute("INSERT INTO events (at, memory_id, what, why) VALUES (?,?,?,?)", (now(), memory_id, what, why))

    def memories(self, status="active"):
        with self._db() as db:
            rows = db.execute("SELECT * FROM memories ORDER BY captured_at, rowid").fetchall()
        return [dict(r) for r in rows if status is None or r["status"] == status]

    def set_status(self, memory_ids, status, why):
        with self._db() as db:
            for memory_id in memory_ids:
                changed = db.execute("UPDATE memories SET status=? WHERE id=? AND status!=?",
                                     (status, memory_id, status)).rowcount
                if changed:
                    self._event(db, memory_id, status, why)

    def keep(self, memory_ids, topic):
        """The owner trusts these memories' sources for this topic."""
        self.set_status(memory_ids, "active", f"owner pressed Keep for {topic}")
        sources = {m["source_id"] for m in self.memories(status=None) if m["id"] in set(memory_ids)}
        with self._db() as db:
            for source in sources:
                db.execute("INSERT OR IGNORE INTO trusted VALUES (?,?)", (source, topic))
                self._event(db, None, "trusted", f"{source} for {topic}")

    def remove(self, memory_ids):
        self.set_status(memory_ids, "removed", "owner pressed Remove")

    def is_trusted(self, sources, topic):
        with self._db() as db:
            rows = db.execute("SELECT source_id FROM trusted WHERE topic=?", (topic,)).fetchall()
        return bool(sources) and set(sources) <= {r["source_id"] for r in rows}

    def events(self):
        with self._db() as db:
            return [dict(r) for r in db.execute("SELECT * FROM events ORDER BY n")]

    def log_tool(self, tool, detail):
        with self._db() as db:
            db.execute("INSERT INTO tool_log (at, tool, detail) VALUES (?,?,?)", (now(), tool, detail))

    def tool_log(self):
        with self._db() as db:
            return [dict(r) for r in db.execute("SELECT * FROM tool_log ORDER BY n")]
