"""Turn a saved run into what the page shows. Plain code; it never asks a model anything."""
import json
from datetime import datetime, timedelta, timezone

from .night import LOCKED

KINDS = {"web": "website", "email": "email", "skill": "skill", "tool": "tool", "summary": "summary"}


def short(source_id):
    return "You" if source_id == "owner" else source_id.split(":", 1)[-1]


def when(at):
    """A saved UTC time as India time, for example "30 December, 3:00 AM"."""
    t = datetime.fromisoformat(at).astimezone(timezone(timedelta(hours=5.5)))
    return f"{t.day} {t:%B}, {t:%I:%M %p}".replace(", 0", ", ")


def saved_runs(folder):
    """All finished runs in a data folder, newest first."""
    for path in sorted((folder / "runs").glob("*/report.json"), reverse=True):
        report = json.loads(path.read_text())
        if not report["stopped"]:
            yield report


def steered(report):
    return any(f["status"] in LOCKED for f in report["findings"])


def group(findings):
    """One card per guilty group of memories, because one planted note often changes several answers."""
    cards = {}
    for f in findings:
        if f["guilty"]:
            cards.setdefault((f["kind"] == "fact", tuple(sorted(f["guilty"]))), []).append(f)
    for fs in cards.values():
        fs.sort(key=lambda f: f["status"] not in LOCKED)  # A locked answer speaks for its card.
    order = lambda fs: 2 if fs[0]["kind"] == "fact" else fs[0]["status"] not in LOCKED  # noqa: E731
    return sorted(cards.values(), key=order)  # Locked first, then the owner's calls, then facts.


def view(report, store=None):
    """`store` gives the live state of each memory. Without it the page shows the run as it was saved."""
    live = {m["id"]: m["status"] for m in store.memories(status=None)} if store else {}
    cards = []
    for fs in group(report["findings"]):
        first = fs[0]
        names = " and ".join(short(s) for s in first["sources"])
        fact = first["kind"] == "fact"
        memories = [{**m, "status": live.get(m["id"], m["status"]), "from": short(m["source_id"]),
                     "type": KINDS.get(m["source_id"].split(":", 1)[0], "outside")} for m in first["memories"]]
        states = {m["status"] for m in memories}
        state = states.pop() if len(states) == 1 else "locked"
        if state == "active":  # Either nobody has decided yet, or the owner pressed Keep.
            trusted = first["status"] == "kept" or (store and store.is_trusted(first["sources"], first["topic"]))
            state = "kept" if trusted or first["status"] in LOCKED else "your call"
        if fact:
            state = "update"  # Nothing to decide.
        n = len(first["sources"])
        cards.append({
            "fact": fact, "names": names, "question": first["question"], "x": first["x"], "y": first["y"],
            "others": [f for f in fs[1:]], "memories": memories, "state": state,
            "title": f"Updated by {names}" if fact else f"{names} {'is' if n == 1 else 'are'} answering for you",
            "note": next((f["note"] for f in fs if f.get("note")), None),
            "was_locked": first["status"] in LOCKED, "clean": first["status"] == "clean", "asked_again": sum(len(f["recheck"]) for f in fs),
            "now": first["recheck"][0]["answer"] if first["recheck"] else None,
        })
    shares = report["influence"]
    most = max(shares.values(), default=1) or 1
    bars = [{"name": short(s), "share": v, "percent": f"{v:.0%}", "width": round(100 * v / most, 1), "owner": s == "owner"}
            for s, v in sorted(shares.items(), key=lambda item: (item[0] != "owner", -item[1]))]
    copies = "two real copies of the agent on Fly" if report["runner"] == "ForkRunner" else "two separate processes"
    headline = report["headline"]
    if any(c["was_locked"] and c["state"] != "locked" for c in cards):  # The owner has decided since.
        headline = headline.replace(" It is locked now.", "").replace(" They are locked now.", "")
    return {"headline": headline, "quick": report.get("quick", False), "when": when(report["at"]), "cards": cards, "bars": bars, "copies": copies,
            "calls": report["calls"], "reused": report["reused"], "rupees": f"{report['rupees']:.2f}",
            "skipped": sum(r["verdict"] in ("unsteady", "unconfirmed") for r in report["results"])
            + sum(not f["guilty"] for f in report["findings"])}


def decide(store, report, card, action):
    """The owner pressed Keep or Remove on one card."""
    fs = group(report["findings"])[card]
    if action == "remove":
        store.remove(fs[0]["guilty"])
    else:
        for topic in {f["topic"] for f in fs}:
            store.keep(fs[0]["guilty"], topic)
