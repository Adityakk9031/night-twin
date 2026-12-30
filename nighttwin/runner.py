"""Where the twins live. The check only uses start, ask, ask_both and stop."""
import fcntl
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
from .sprite import MAIN, TWINS, SpriteError, Sprites, on_sprite
from .store import Store


class Runner:
    """Shared bookkeeping. A subclass says how to start, reach and stop the twins."""

    def __init__(self, budget_rs, answers=None):
        self.budget_rs, self.calls, self.rupees = budget_rs, 0, 0.0
        self.saved = answers  # An Answers file, or None to always ask again.
        self.say = lambda step: None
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


class ForkRunner(Runner):
    """Each twin is a real copy of nt-main, made for this run and deleted after it."""

    BATCH = 8  # Fly cuts off a command between Sprites after 40 seconds, so send few questions at a time.

    def __init__(self, budget_rs, answers=None, data=None, sprites=None):
        super().__init__(budget_rs, answers)
        self.data = Path(data or ROOT / "data")
        self.sprites = sprites or Sprites()
        self.turn = None

    def _python(self, twin, *args):
        """Run the twin program on a twin."""
        return self.sprites.run(twin, ["sh", "-c", 'cd "$0" && exec .venv/bin/python -m nighttwin.twin "$@"',
                                       str(ROOT), *args])

    def start(self, memories):
        super().start(memories)
        name = self.sprites.my_name()
        if name != MAIN:
            raise SpriteError(f"The night check only runs on {MAIN}. This is {name}.")
        # The 3 AM check and a visitor's check use the same two names, so they take turns.
        self.turn = open(Path(tempfile.gettempdir()) / "night-twin.lock", "w")
        fcntl.flock(self.turn, fcntl.LOCK_EX)
        self._delete_twins()  # Leftovers from a crashed run.
        self.say(f"Saving a checkpoint of {MAIN}")
        checkpoint = self.sprites.checkpoint()
        self.say("Copying it into two new Sprites")
        for twin in TWINS:
            self.sprites.fork(checkpoint, twin)
        self.say("Deleting every outside memory from Twin A, and checking both are offline")
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(self._prepare, TWINS))

    def _prepare(self, twin):
        ready = json.loads(self._python(twin, "--become", twin, str(self.data)))
        if ready["ids"] != [m["id"] for m in self.notes[twin]]:
            raise SpriteError(f"{TWINS[twin]} does not hold exactly the memories it should.")
        rules = json.loads(self.sprites.run(twin, ["sprite-env", "policy", "network", "get"]))["rules"]
        if rules != [{"action": "deny", "domain": "*"}]:
            raise SpriteError(f"{TWINS[twin]} can reach the internet. Block it on {MAIN} first.")

    def _send(self, twin, request):
        database = self.data / ("twin.db" if twin == "a" else "nt.db")
        total = {"answers": [], "calls": 0, "rupees": 0.0}
        for i in range(0, len(request["jobs"]), self.BATCH):
            part = {**request, "jobs": request["jobs"][i:i + self.BATCH],
                    "budget_rs": request["budget_rs"] - total["rupees"]}
            try:
                out = self._python(twin, str(database), json.dumps(part))
            except SpriteError:  # Once more: asking a question twice does no harm.
                out = self._python(twin, str(database), json.dumps(part))
            reply = json.loads(out)
            total = {k: total[k] + reply[k] for k in total}
        return total

    def stop(self):
        if self.turn is None:  # Another check may own the twins now.
            return
        try:
            self._delete_twins()
            self.say("Both twins are deleted")
        finally:
            self.turn.close()  # Also gives up the turn.
            self.turn = None

    def _delete_twins(self):
        problems = []
        for name in TWINS.values():
            try:
                self.sprites.delete(name)
            except Exception as error:  # Always try the other one too.
                problems.append(f"{name}: {error}")
        if problems:
            raise SpriteError("Could not delete " + "; ".join(problems))


def make_runner(budget_rs, answers, data):
    """Real copies on Fly, separate processes on a laptop."""
    return ForkRunner(budget_rs, answers, data) if on_sprite() else LocalRunner(budget_rs, answers)
