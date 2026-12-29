"""Where the twins live. The check only uses start, ask, ask_both and stop."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .answers import Answers
from .ask import build_messages, option_order
from .llm import CONFIG, ROOT, BudgetExceeded, LLMError
from .store import Store


class Runner:
    """Shared bookkeeping. A subclass says how to start, reach and stop the twins."""

    def __init__(self, budget_rs, answers=None):
        self.budget_rs, self.calls, self.rupees = budget_rs, 0, 0.0
        self.saved = answers  # An Answers file, or None to always ask again.
        self.notes = None  # Filled by start(). Without it, saved answers would match the wrong memories.

    def start(self, memories):
        """Remember what each twin knows. Subclasses must call this first."""
        self.notes = {"a": [m for m in memories if not m["outside"]], "b": memories}

    def _key(self, twin, job):
        if self.notes is None:
            raise RuntimeError("The runner did not call super().start(memories).")
        texts = [m["text"] for m in self.notes[twin] if job["use"] is None or m["id"] in job["use"]]
        options = option_order(job["options"], job["number"])
        return Answers.key(CONFIG["main_model"], build_messages(texts, job["question"], options))

    def stop(self):
        raise NotImplementedError

    def _send(self, twin, request):
        """Send one request to twin "a" or "b" and return its reply."""
        raise NotImplementedError

    def ask(self, twin, jobs, parallel=2, share=1.0):
        """Answer the jobs, sending the twin only those with no saved answer."""
        if self.saved is None:
            return self._ask_twin(twin, jobs, parallel, share)
        keys = [self._key(twin, job) for job in jobs]
        answers = [self.saved.get(key) for key in keys]
        missing = [i for i, answer in enumerate(answers) if answer is None]
        if missing:
            for i, answer in zip(missing, self._ask_twin(twin, [jobs[i] for i in missing], parallel, share)):
                answers[i] = answer
                self.saved.put(keys[i], answer)
        return answers

    def _ask_twin(self, twin, jobs, parallel, share):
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

    def __init__(self, budget_rs, answers=None):
        super().__init__(budget_rs, answers)
        self.folders = {}

    def start(self, memories):
        super().start(memories)
        for twin in "ab":
            self.folders[twin] = Path(tempfile.mkdtemp(prefix=f"nt-twin-{twin}-"))
            # Twin A's file is built from owner rows only, so outside text is never written to it.
            rows = [m for m in memories if twin == "b" or not m["outside"]]
            Store(self.folders[twin] / "twin.db").copy_in(rows)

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
