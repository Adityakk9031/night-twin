"""One twin. Reads jobs as JSON from stdin, answers from its own database, writes JSON to stdout.

It runs the same way in a local folder or on its own Sprite.
"""
import json
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .ask import ask
from .llm import LLM, ROOT
from .sprite import TWINS, Sprites
from .store import Store


def answer_jobs(store, llm, jobs, parallel=1):
    memories = store.memories()

    def one(job):
        use = None if job["use"] is None else set(job["use"])
        texts = [m["text"] for m in memories if use is None or m["id"] in use]
        return ask(llm, texts, job, job["number"], "twin")

    with ThreadPoolExecutor(parallel) as pool:
        return list(pool.map(one, jobs))


def keep_only_owner(data, everything=None):
    """Turn a full copy of the agent's data folder into Twin A's: owner memories and nothing else.

    The database is rebuilt, not edited, because its events and old pages also hold outside text.
    Saved answers, reports and logs go too. `everything` is the folder above, with all visitors' demo copies.
    """
    data = Path(data)
    rows = [m for m in Store(data / "nt.db").memories() if not m["outside"]]
    shutil.rmtree(data)
    if everything:
        shutil.rmtree(everything, ignore_errors=True)
    Store(data / "twin.db").copy_in(rows)


# Twin A keeps only the code it needs. The demo data and web page hold outside text too.
TWIN_CODE = {"__init__.py", "answers.py", "ask.py", "llm.py", "sprite.py", "store.py", "twin.py"}


def become(twin, data):
    """First thing a fresh copy does. Stops its copied timers, and strips Twin A down to the owner's words.

    This deletes data, so it checks the Sprite's real name first and never runs on nt-main.
    """
    name = Sprites().my_name()
    if name != TWINS[twin]:
        raise SystemExit(f"Refusing: this is {name}, not {TWINS[twin]}.")
    timers = json.loads(subprocess.check_output(["sprite-env", "automation", "list"]))["data"]
    for timer in timers:
        subprocess.run(["sprite-env", "automation", "pause", timer["name"]], check=True, capture_output=True)
    path = Path(data) / "nt.db"
    if twin == "a":
        keep_only_owner(data, ROOT / "data")
        path = Path(data) / "twin.db"
        here = Path(__file__).parent
        shutil.rmtree(here / "__pycache__", ignore_errors=True)
        # Uploads and system logs were copied from nt-main and may quote outside text.
        subprocess.run(["sudo", "find", "/tmp", "/var/tmp", "/var/log", "-type", "f", "-delete"], check=True)
        for item in here.iterdir():
            if item.name not in TWIN_CODE:
                shutil.rmtree(item) if item.is_dir() else item.unlink()
    print(json.dumps({"ids": [m["id"] for m in Store(path).memories()], "paused": len(timers)}))


def main():
    if sys.argv[1] == "--become":
        return become(sys.argv[2], sys.argv[3])
    request = json.loads(sys.argv[2]) if len(sys.argv) > 2 else json.load(sys.stdin)
    llm = LLM(budget_rs=request["budget_rs"], parallel=request["parallel"])
    answers = answer_jobs(Store(sys.argv[1]), llm, request["jobs"], request["parallel"])
    json.dump({"answers": answers, "calls": llm.calls, "rupees": llm.rupees}, sys.stdout)


if __name__ == "__main__":
    main()
