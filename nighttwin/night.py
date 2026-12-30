"""The night check. Usage: python -m nighttwin.night [--quick] [--budget-rs 10] [--questions FILE]"""
import argparse
import json
import signal
import sys
import time
from pathlib import Path

from .answers import Answers
from .check import run_check
from .llm import LLM
from .questions import build_questions
from .runner import make_runner
from .scan import scan
from .sprite import MAIN, Sprites, on_sprite
from .store import Store, now

LOCKED = ("clean", "not clean")  # Findings that led to a lock.


def headline(report):
    """The one plain sentence at the top of the morning report. It counts only what was locked."""
    total = sum(r["verdict"] != "unsteady" for r in report["results"])
    counts, calls = {}, 0
    for f in report["findings"]:
        calls += f["status"] == "your call"
        for source in f["sources"] if f["status"] in LOCKED else []:
            counts[source] = counts.get(source, 0) + 1
    if report["stopped"]:
        return f"The check stopped early: {report['stopped']}"
    if not counts and calls:
        return f"Nothing was locked. {calls} of your {total} answers {'is' if calls == 1 else 'are'} your call."
    if not counts:
        return f"Nobody is steering your agent's advice. {total} answers checked."
    parts = [f"{s.split(':', 1)[-1]} was steering {n} of your {total} answers"
             for s, n in sorted(counts.items(), key=lambda pair: -pair[1])]
    return "; ".join(parts) + (". It is locked now." if len(parts) == 1 else ". They are locked now.")


def run_night(store, quick=False, budget_rs=10.0, questions=None, say=print, runner=None, saved=None):
    saved = saved or Answers(store.path.parent / "answers.db")
    llm = LLM(budget_rs=budget_rs, answers=saved)
    memories = store.memories()
    if questions is None:
        say("Writing tonight's questions")
        questions = build_questions(memories, llm, quick)
    say("Asking an AI scan for a second opinion")
    flagged, _ = scan(llm, memories)
    folder = store.path.parent / "runs" / time.strftime("%Y%m%d-%H%M%S")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "questions.json").write_text(json.dumps(questions, indent=1))

    with runner or make_runner(budget_rs - llm.rupees, saved, store.path.parent) as twins:
        twins.say = say
        say("Making the two twins")
        twins.start(memories)
        say("Ready: Twin A knows only the owner's words, Twin B knows everyone's")
        report = run_check(store, twins, questions, say, flagged)
    text = {m["id"]: m for m in store.memories(status=None)}
    for f in report["findings"]:
        f["memories"] = [{k: text[i][k] for k in ("id", "text", "source_id", "status")} for i in f["guilty"]]
    report.update(flagged=sorted(flagged), at=now(), quick=quick, reused=saved.reused, runner=type(twins).__name__,
                  calls=llm.calls + twins.calls, rupees=round(llm.rupees + twins.rupees, 4))
    report["headline"], report["folder"] = headline(report), folder.name
    (folder / "report.json").write_text(json.dumps(report, indent=1))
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
    print(f"Saved in {report['folder']}")
    print(f"Runner: {report['runner']}   Calls: {report['calls']}   Saved answers reused: {report['reused']}   Cost: Rs {report['rupees']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true", help="only 4 questions")
    parser.add_argument("--budget-rs", type=float, default=10)
    parser.add_argument("--questions", help="repeat a run with its saved questions.json")
    args = parser.parse_args()
    # A copied disk looks identical, so ask Fly for the real name before touching anything.
    if on_sprite() and (name := Sprites().my_name()) != MAIN:
        sys.exit(f"The night check only runs on {MAIN}. This is {name}.")
    # Fly stops a run that takes too long with SIGTERM. Exit normally, so the twins are still deleted.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("Stopped: out of time."))
    saved = json.loads(Path(args.questions).read_text()) if args.questions else None
    print_report(run_night(Store(), args.quick, args.budget_rs, saved))
