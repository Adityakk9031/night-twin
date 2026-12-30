"""What makes a public page safe: every visitor gets an own copy that resets, and there are hard limits."""
import re
import shutil
import sqlite3
import subprocess
import threading
import time
from contextlib import closing
from pathlib import Path

from .seed import seed
from .sprite import on_sprite
from .store import Store

RUNS_PER_HOUR = 6
RUPEES_PER_DAY = 25
RUPEES_PER_RUN = 2
MAX_MEMORIES = 60
KEEP_SECONDS = 2 * 3600
MAX_COPIES = 200
INDIA = 5.5 * 3600


class Visitors:
    """One small database per visitor, copied from the seeded demo. Priya's real store is never opened here."""

    def __init__(self, folder):
        self.folder = Path(folder)
        self.lock = threading.Lock()

    def path(self, visitor):
        if not re.fullmatch(r"[A-Za-z0-9_-]{22}", visitor):  # It becomes a folder name.
            raise ValueError("Bad visitor id.")
        return self.folder / visitor / "nt.db"

    def exists(self, visitor):
        return self.path(visitor).exists()

    def store(self, visitor):
        path = self.path(visitor)
        with self.lock:
            if not path.exists():
                self._clean()
                fresh = self.folder / "seed.db"
                if not fresh.exists():
                    self.folder.mkdir(parents=True, exist_ok=True)
                    seed(Store(self.folder / "making.db"))
                    (self.folder / "making.db").rename(fresh)
                path.parent.mkdir()
                shutil.copy(fresh, path)
        return Store(path)

    def reset(self, visitor):
        shutil.rmtree(self.path(visitor).parent, ignore_errors=True)

    def _clean(self):
        copies = sorted(self.folder.glob("*/nt.db"), key=lambda p: p.stat().st_mtime, reverse=True)
        for i, path in enumerate(copies):
            if i >= MAX_COPIES - 1 or time.time() - path.stat().st_mtime > KEEP_SECONDS:
                shutil.rmtree(path.parent, ignore_errors=True)


class Limits:
    """Counts runs and rupees for all visitors together. Kept on disk, so a restart does not reset it."""

    def __init__(self, path, clock=time.time):
        self.path, self.clock = Path(path), clock
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._db()) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS used (at REAL, what TEXT, amount REAL)")

    def _db(self):
        return sqlite3.connect(self.path, timeout=10)

    def add(self, what, amount=1.0):
        with closing(self._db()) as db, db:
            db.execute("INSERT INTO used VALUES (?,?,?)", (self.clock(), what, amount))

    def _sum(self, what, since):
        with closing(self._db()) as db:
            return db.execute("SELECT COALESCE(SUM(amount), 0) FROM used WHERE what=? AND at>?", (what, since)).fetchone()[0]

    def rupees_left(self):
        midnight = (self.clock() + INDIA) // 86400 * 86400 - INDIA  # The day starts at midnight in India.
        return RUPEES_PER_DAY - self._sum("rupees", midnight)

    def why_no_run(self):
        """A plain reason, or None if a run may start."""
        if self._sum("run", self.clock() - 3600) >= RUNS_PER_HOUR:
            return f"This demo allows {RUNS_PER_HOUR} checks an hour for everyone together, and they are used up. Try again a little later."
        if self.rupees_left() < RUPEES_PER_RUN:
            return f"This demo may spend Rs {RUPEES_PER_DAY} a day on AI answers, and today's money is used up. It starts again at midnight in India."
        return None


def stay_awake():
    """Fly puts a Sprite to sleep when nobody is looking. A check must finish first, so its twins get deleted."""
    if on_sprite():
        subprocess.run(["sprite-env", "keep-awake", "--for", "5m"], capture_output=True, timeout=30)


class Check:
    """Runs one quick check at a time in the background, and remembers its steps."""

    def __init__(self, limits, run):
        self.limits, self.run = limits, run
        self.lock = threading.Lock()
        self.visitor, self.state, self.steps = None, "idle", []

    def start(self, visitor, store):
        """Returns a reason why it did not start, or None."""
        with self.lock:
            if self.state == "running":
                return "Another check is running right now. Try again in a minute."
            why = self.limits.why_no_run()
            if why:
                return why
            self.limits.add("run")
            self.visitor, self.state, self.steps = visitor, "running", []
        threading.Thread(target=self._work, args=(store,)).start()
        return None

    def _work(self, store):
        cost, state = 1.0, "failed"  # If it breaks we do not know the cost, so count a full rupee.
        try:
            stay_awake()
            report = self.run(store, self.steps.append)
            cost, state = report["rupees"], "failed" if report["stopped"] else "done"
        except BaseException as error:
            print(f"Quick check failed: {type(error).__name__}: {str(error)[:300]}", flush=True)
        self.limits.add("rupees", cost)
        self.state = state

    def status(self, visitor):
        if visitor != self.visitor:  # Steps quote a visitor's memories, so only that visitor sees them.
            return {"state": "idle", "steps": []}
        return {"state": self.state, "steps": list(self.steps)}
