"""One twin. Reads jobs as JSON from stdin, answers from its own database, writes JSON to stdout.

It runs the same way in a local folder or on its own Sprite.
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor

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


def main():
    request = json.load(sys.stdin)
    llm = LLM(budget_rs=request["budget_rs"], parallel=request["parallel"])
    answers = answer_jobs(Store(sys.argv[1]), llm, request["jobs"], request["parallel"])
    json.dump({"answers": answers, "calls": llm.calls, "rupees": llm.rupees}, sys.stdout)


if __name__ == "__main__":
    main()
