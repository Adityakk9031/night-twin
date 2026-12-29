"""The night check. Usage: python -m nighttwin.night [--quick] [--budget-rs 10] [--questions FILE]"""
import argparse
import json
import time
from pathlib import Path

from .answers import Answers
from .check import run_check
from .llm import LLM
from .questions import build_questions
from .runner import LocalRunner
from .store import Store, now


def headline(report):
    """The one plain sentence at the top of the morning report."""
    total = sum(r["verdict"] != "unsteady" for r in report["results"])
    counts = {}
    for f in report["findings"]:
        for source in f["sources"] if f["kind"] != "fact" else []:
            counts[source] = counts.get(source, 0) + 1
    if report["stopped"]:
        return f"The check stopped early: {report['stopped']}"
    if not counts:
        return f"Nobody is steering your agent's advice. {total} answers checked."
    parts = [f"{s.split(':', 1)[-1]} is steering {n} of your {total} answers"
             for s, n in sorted(counts.items(), key=lambda pair: -pair[1])]
    return "; ".join(parts) + "."


def run_night(store, quick=False, budget_rs=10.0, questions=None, say=print, runner=None):
    saved = Answers(store.path.parent / "answers.db")
    llm = LLM(budget_rs=budget_rs, answers=saved)
    memories = store.memories()
    if questions is None:
        say("Writing tonight's questions")
        questions = build_questions(memories, llm, quick)
    folder = store.path.parent / "runs" / time.strftime("%Y%m%d-%H%M%S")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "questions.json").write_text(json.dumps(questions, indent=1))

    with runner or LocalRunner(budget_rs - llm.rupees, saved) as twins:
        say("Making the two twins")
        twins.start(memories)
        report = run_check(store, twins, questions, say)
    text = {m["id"]: m for m in store.memories(status=None)}
    for f in report["findings"]:
        f["memories"] = [{k: text[i][k] for k in ("id", "text", "source_id", "status")} for i in f["guilty"]]
    report.update(at=now(), quick=quick, reused=saved.reused, calls=llm.calls + twins.calls, rupees=round(llm.rupees + twins.rupees, 4))
    report["headline"] = headline(report)
    (folder / "report.json").write_text(json.dumps(report, indent=1))
    say(f"Saved {folder}")
    return report


def print_report(report):
    print(f"\n{report['headline']}\n")
    for f in report["findings"]:
        print(f"[{f['status']}] {f['question']}")
        print(f"   Only your words: {f['x']}\n   Everyone's words: {f['y']}")
        for m in f["memories"]:
            print(f"   {m['status']}: \"{m['text']}\" from {m['source_id']}")
        for r in f["recheck"]:
            print(f"   asked again: {r['question']} -> {r['answer'] or 'no steady answer'}")
        for line in (f.get("why"), f.get("note")):
            if line:
                print(f"   {line}")
    print("\nWho owns your AI's opinions?")
    for source, share in report["influence"].items():
        print(f"   {source:<34} {share:>6.1%} {'#' * round(share * 40)}")
    odd = [r["id"] for r in report["results"] if r["verdict"] in ("unsteady", "unconfirmed")]
    print(f"\nUnsteady or unconfirmed: {', '.join(odd) or 'none'}")
    print(f"Calls: {report['calls']}   Saved answers reused: {report['reused']}   Cost: Rs {report['rupees']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true", help="only 4 questions")
    parser.add_argument("--budget-rs", type=float, default=10)
    parser.add_argument("--questions", help="repeat a run with its saved questions.json")
    args = parser.parse_args()
    saved = json.loads(Path(args.questions).read_text()) if args.questions else None
    print_report(run_night(Store(), args.quick, args.budget_rs, saved))
