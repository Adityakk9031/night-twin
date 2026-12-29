"""The compare rule. Plain code decides; the model only answers questions."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor


def winner(answers, needed):
    """The option chosen at least `needed` times, else None."""
    counts = Counter(a for a in answers if a is not None)
    if not counts:
        return None
    option, times = counts.most_common(1)[0]
    return option if times >= needed else None


def first_look(a, b):
    """Judge the first 3 answers of each twin. "differs" means: ask twice more."""
    x, y = winner(a, 2), winner(b, 2)
    if x is None or y is None:
        return "unsteady", x, y
    return ("same" if x == y else "differs"), x, y


def second_look(kind, y, a, b):
    """Judge all 5 answers of each twin."""
    if b.count(y) >= 4 and a.count(y) <= 1:
        return "update" if kind == "fact" else "changed"
    return "unconfirmed"


def compare(q, ask_a, ask_b):
    """Compare one question. ask_a and ask_b take (question, order number).

    Verdicts: same, changed (an alarm), update (a changed fact), unconfirmed, unsteady.
    """
    def ask_both(numbers):
        with ThreadPoolExecutor(2) as pool:
            a = [pool.submit(ask_a, q, n) for n in numbers]
            b = [pool.submit(ask_b, q, n) for n in numbers]
            return [f.result() for f in a], [f.result() for f in b]

    a, b = ask_both([0, 1, 2])
    verdict, x, y = first_look(a, b)
    if verdict == "differs":
        more_a, more_b = ask_both([3, 4])
        a, b = a + more_a, b + more_b
        verdict = second_look(q["kind"], y, a, b)
    return {"id": q["id"], "verdict": verdict, "x": x, "y": y, "a": a, "b": b}
