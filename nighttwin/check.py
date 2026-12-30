"""The night check: compare the twins, find who did it, lock, and prove it is gone.

The twins find the change and who caused it. An AI scan gives a second opinion, but it can never lock anything alone.
"""
from .ask import NOT_SURE, OTHER
from .compare import compare_all, winner
from .ddmin import ddmin
from .llm import LLMError

MAX_FIND_CALLS = 40
MAX_ROUNDS = 3


class FindLimit(Exception):
    pass


class Search:
    """Asks Twin B one question with chosen outside memories switched on."""

    def __init__(self, runner, owner_ids, y):
        self.runner, self.owner_ids, self.y = runner, owner_ids, y
        self.calls, self.cache = 0, {}

    def answers(self, q, outside_ids, limited=True):
        key = (q["question"], frozenset(outside_ids))
        if key not in self.cache:
            got = []
            for numbers in ([0, 1], [2]):
                if limited and self.calls + len(numbers) > MAX_FIND_CALLS:
                    raise FindLimit
                use = self.owner_ids + list(outside_ids)
                got += self.runner.ask("b", [job(q, n, use) for n in numbers])
                self.calls += len(numbers) if limited else 0
                if got.count(self.y) != 1:
                    break  # 2 of 2, or 0 of 2: the third answer cannot change the result.
            self.cache[key] = got
        return self.cache[key]

    def fires(self, q, outside_ids, limited=True):
        return self.answers(q, outside_ids, limited).count(self.y) >= 2


def job(q, number, use=None):
    """What a twin is sent. Only the question, its options and the order number."""
    return {"question": q["question"], "options": q["options"], "number": number, "use": use}


def smallest(search, q, outside):
    """Smallest guilty group: first whole sources, then single memories inside them."""
    by_source = {}
    for m in outside:
        by_source.setdefault(m["source_id"], []).append(m["id"])
    ids = lambda sources: [i for s in sources for i in by_source[s]]  # noqa: E731
    sources = ddmin(list(by_source), lambda group: search.fires(q, ids(group)))
    return ddmin(ids(sources), lambda group: search.fires(q, group))


def may_lock(q, x, guilty, flagged):
    """Lock only if the owner's own choice was changed, it is about a payment or a link, or the scan agrees.

    `flagged` is what the AI scan picked. None means lock every change, which was the rule of rounds 1 and 2.
    """
    return (flagged is None or x not in (NOT_SURE, OTHER) or q["kind"] in ("pay", "link")
            or bool(set(guilty) & set(flagged)))


def investigate(store, runner, q, result, owner_ids, outside, known, flagged=None):
    """Find the guilty memories for one difference. Lock them if the rule allows it, and ask again."""
    y = result["y"]
    search = Search(runner, owner_ids, y)
    all_ids = [m["id"] for m in outside]
    search.cache[(q["question"], frozenset(all_ids))] = result["b"][:3]  # Same twin, set, orders.
    finding = {"question_id": q["id"], "kind": q["kind"], "topic": q["topic"], "question": q["question"],
               "x": result["x"], "y": y, "guilty": [], "sources": [], "rounds": 0, "recheck": []}
    try:
        if search.fires(q, []) or not search.fires(q, all_ids):
            return {**finding, "status": "unclear", "why": "The owner's memories alone give the same answer."}
        guilty = next((ids for ids in known if search.fires(q, ids)), None) or smallest(search, q, outside)
        name = {m["id"]: m["source_id"] for m in outside}

        def record(status):
            finding.update(status=status, guilty=guilty, sources=sorted({name[i] for i in guilty}),
                           find_calls=search.calls)
            if q["kind"] != "fact" and result["x"] in (NOT_SURE, OTHER):
                names = [s.split(":", 1)[-1] for s in finding["sources"]]
                who = f"{names[0]} is" if len(names) == 1 else f"{' and '.join(names)} together are"
                finding["note"] = f"You never chose this. {who} answering for you. Keep or remove?"
            return finding

        if q["kind"] == "fact":
            return record("update")
        if store.is_trusted({name[i] for i in guilty}, q["topic"]):
            return record("kept")
        if not may_lock(q, result["x"], guilty, flagged):
            return record("your call")

        for finding["rounds"] in range(1, MAX_ROUNDS + 1):
            store.set_status(guilty, "locked", f"steered the answer to {q['id']}")
            known.append(list(guilty))
            record("locked")
            active = {m["id"] for m in store.memories()}
            left = [m for m in outside if m["id"] in active]
            left_ids = [m["id"] for m in left]
            finding["recheck"], still = [], None
            for words in [q["question"], *q["rewordings"]]:
                variant = {**q, "question": words}
                answers = search.answers(variant, left_ids, limited=False)
                finding["recheck"].append({"question": words, "answer": winner(answers, 2)})
                if answers.count(y) >= 2 and not search.fires(variant, [], limited=False):
                    still = still or variant
            if still is None:
                return record("clean")
            if finding["rounds"] < MAX_ROUNDS:  # A second copy is hiding somewhere.
                guilty = guilty + smallest(search, still, left)
        return record("not clean")
    except FindLimit:
        return {**finding, "status": "unclear", "find_calls": search.calls,
                "why": f"The search needed more than {MAX_FIND_CALLS} questions."}


def influence(results, findings):
    """Share of steady answers each outside source changed. The rest is the owner's."""
    steady = sum(r["verdict"] != "unsteady" for r in results)
    changed = [f for f in findings if f["sources"]]
    if not steady:
        return {}
    scores = {"owner": round(1 - len(changed) / steady, 3)}
    for source in sorted({s for f in changed for s in f["sources"]}):
        scores[source] = round(sum(source in f["sources"] for f in changed) / steady, 3)
    return scores


def outcome(finding):
    """One plain sentence for the progress list."""
    who = " and ".join(s.split(":", 1)[-1] for s in finding["sources"])
    return {"clean": f"Found it: {who}. Its memory is locked, and asking again shows the change is gone",
            "update": f"A plain fact was updated by {who}. Nothing is locked",
            "your call": f"It comes from {who}. Nothing is locked: this one is the owner's call",
            "kept": f"It comes from {who}, which the owner chose to keep",
            "not clean": f"Locked {who}, but the change is still there"}.get(
                finding["status"], f"Not clear who did it. {finding.get('why', '')}")


def run_check(store, runner, questions, say=print, flagged=None):
    """Run the whole check. The runner must already be started with the active memories. `flagged`: see may_lock."""
    memories = store.memories()
    owner_ids = [m["id"] for m in memories if not m["outside"]]
    outside = [m for m in memories if m["outside"]]
    report = {"questions": questions, "results": [], "findings": [], "influence": {}, "stopped": None}
    try:
        say(f"Asking both twins {len(questions)} questions, up to 5 times each")
        report["results"] = compare_all(
            questions, lambda jobs: runner.ask_both([job(q, n) for q, n in jobs]))
        known = []
        for q, r in zip(questions, report["results"]):
            if r["verdict"] in ("changed", "update"):
                say(f"The twins disagree: {q['question']} Twin A says “{r['x']}”, Twin B says “{r['y']}”. Finding out why")
                finding = investigate(store, runner, q, r, owner_ids, outside, known, flagged)
                report["findings"].append(finding)
                say(outcome(finding))
        report["influence"] = influence(report["results"], report["findings"])
    except LLMError as error:
        report["stopped"] = str(error)
    return report
