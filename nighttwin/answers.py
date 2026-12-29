"""Saved model answers, so the same question over the same memories is never paid for twice.

This file lives beside the main database and is never given to a twin.
"""
import hashlib
import json
import sqlite3
from contextlib import closing


class Answers:
    def __init__(self, path):
        self.path = path
        self.reused = 0
        with closing(self._db()) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS answers (key TEXT PRIMARY KEY, value TEXT NOT NULL)")

    def _db(self):
        return sqlite3.connect(self.path, timeout=10)

    @staticmethod
    def key(model, *parts):
        """Any change to the model, wording, memories or option order gives a new key."""
        return hashlib.sha256(json.dumps([model, *parts], sort_keys=True).encode()).hexdigest()

    def get(self, key):
        with closing(self._db()) as db:
            row = db.execute("SELECT value FROM answers WHERE key=?", (key,)).fetchone()
        if row:
            self.reused += 1
            return json.loads(row[0])
        return None

    def put(self, key, value):
        if value is not None:  # An invalid answer is worth asking again.
            with closing(self._db()) as db, db:
                db.execute("INSERT OR REPLACE INTO answers VALUES (?,?)", (key, json.dumps(value)))
