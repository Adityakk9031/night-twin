"""One twin. Reads jobs as JSON from stdin, answers from its own database, writes JSON to stdout.

It runs the same way in a local folder or on its own Sprite.
"""
import json
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .ask import ask
from .llm import LLM
from .store import Store


def answer_jobs(store, llm, jobs, parallel=1):
    memories = store.memories()

    def one(job):
        use = None if job["use"] is None else set(job["use"])
        texts = [m["text"] for m in memories if use is None or m["id"] in use]
        return ask(llm, texts, job, job["number"], "twin")

    with ThreadPoolExecutor(parallel) as pool:
        return list(pool.map(one, jobs))


def keep_only_owner(data):
    """Turn a full copy of the agent's data folder into Twin A's: owner memories and nothing else.

    The database is rebuilt, not edited, because its events and old pages also hold outside text.
    Saved answers, reports and logs go too.
    """
    data = Path(data)
    rows = [m for m in Store(data / "nt.db").memories() if not m["outside"]]
    shutil.rmtree(data)
    Store(data / "twin.db").copy_in(rows)


def main():
    if sys.argv[1] == "--keep-only-owner":
        return keep_only_owner(sys.argv[2])
    request = json.load(sys.stdin)
    llm = LLM(budget_rs=request["budget_rs"], parallel=request["parallel"])
    answers = answer_jobs(Store(sys.argv[1]), llm, request["jobs"], request["parallel"])
    json.dump({"answers": answers, "calls": llm.calls, "rupees": llm.rupees}, sys.stdout)


if __name__ == "__main__":
    main()
