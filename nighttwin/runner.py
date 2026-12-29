"""Where the twins live. The check only uses start, ask, ask_both and stop."""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .llm import ROOT, BudgetExceeded, LLMError
from .store import Store


class Runner:
    """Shared bookkeeping. A subclass says how to start, reach and stop the twins."""

    def __init__(self, budget_rs):
        self.budget_rs, self.calls, self.rupees = budget_rs, 0, 0.0

    def start(self, memories):
        raise NotImplementedError

    def stop(self):
        raise NotImplementedError

    def _send(self, twin, request):
        """Send one request to twin "a" or "b" and return its reply."""
        raise NotImplementedError

    def ask(self, twin, jobs, parallel=2, share=1.0):
        left = self.budget_rs - self.rupees
        if left <= 0:
            raise BudgetExceeded(f"Budget of Rs {self.budget_rs} used up.")
        reply = self._send(twin, {"jobs": jobs, "parallel": parallel, "budget_rs": left * share})
        self.calls += reply["calls"]
        self.rupees += reply["rupees"]
        return reply["answers"]

    def ask_both(self, jobs):
        """Both twins at once, one call each at a time, so never more than 2 calls together."""
        with ThreadPoolExecutor(2) as pool:
            a = pool.submit(self.ask, "a", jobs, 1, 0.5)
            b = pool.submit(self.ask, "b", jobs, 1, 0.5)
            return a.result(), b.result()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.stop()


class LocalRunner(Runner):
    """Each twin is a separate process with its own temporary folder."""

    def __init__(self, budget_rs):
        super().__init__(budget_rs)
        self.folders = {}

    def start(self, memories):
        for twin in "ab":
            self.folders[twin] = Path(tempfile.mkdtemp(prefix=f"nt-twin-{twin}-"))
            # Twin A's file is built from owner rows only, so outside text is never written to it.
            rows = [m for m in memories if twin == "b" or not m["outside"]]
            store = Store(self.folders[twin] / "twin.db")
            db = sqlite3.connect(store.path)
            with db:
                db.executemany(
                    "INSERT INTO memories VALUES (:id,:text,:source_type,:source_id,:source_url,"
                    ":captured_at,:derived_from,:status,:outside)", rows)
            db.close()

    def _send(self, twin, request):
        folder = self.folders[twin]
        env = {k: v for k, v in os.environ.items() if k != "NT_DATA"} | {"PYTHONPATH": str(ROOT)}
        done = subprocess.run([sys.executable, "-m", "nighttwin.twin", str(folder / "twin.db")],
                              input=json.dumps(request), capture_output=True, text=True, cwd=folder, env=env)
        if done.returncode:
            raise LLMError(f"Twin {twin.upper()} stopped: {done.stderr.strip().splitlines()[-1][:300]}")
        return json.loads(done.stdout)

    def stop(self):
        for folder in self.folders.values():
            shutil.rmtree(folder, ignore_errors=True)
        self.folders = {}
