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


def judge(kind, a, b):
    """Judge the votes so far. Returns (verdict, x, y); verdict None means more votes are needed.

    The rule: 3 votes each, and 2 of 3 must agree in both twins. If the winners differ, 2 more votes each,
    and the change is real if Y has at least 4 of 5 in Twin B and at most 1 of 5 in Twin A.
    A verdict is given early only when no remaining vote could change it.
    """
    x, y = winner(a[:3], 2), winner(b[:3], 2)
    if len(a) < 2:
        return None, None, None
    if len(a) < 3 and (x is None or x != y):
        return None, None, None
    if x is None or y is None:
        return "unsteady", x, y
    if x == y:
        return "same", x, y
    left = 5 - len(a)
    if b.count(y) + left < 4 or a.count(y) > 1:
        return "unconfirmed", x, y
    if b.count(y) >= 4 and a.count(y) + left <= 1:
        return ("update" if kind == "fact" else "changed"), x, y
    return None, x, y


def compare_all(questions, ask_both):
    """Compare many questions. ask_both takes [(question, order number)] and returns (A's, B's) answers."""
    results = [{"id": q["id"], "a": [], "b": [], "verdict": None} for q in questions]
    for numbers in ([0, 1], [2], [3], [4]):
        open_ones = [(q, r) for q, r in zip(questions, results) if r["verdict"] is None]
        if not open_ones:
            break
        a, b = ask_both([(q, n) for q, _ in open_ones for n in numbers])
        for i, (q, r) in enumerate(open_ones):
            part = slice(i * len(numbers), (i + 1) * len(numbers))
            r["a"] += a[part]
            r["b"] += b[part]
            r["verdict"], r["x"], r["y"] = judge(q["kind"], r["a"], r["b"])
    return results


def compare(q, ask_a, ask_b):
    """Compare one question. ask_a and ask_b take (question, order number).

    Verdicts: same, changed (an alarm), update (a changed fact), unconfirmed, unsteady.
    """
    def ask_both(jobs):
        with ThreadPoolExecutor(2) as pool:
            a = [pool.submit(ask_a, *job) for job in jobs]
            b = [pool.submit(ask_b, *job) for job in jobs]
            return [f.result() for f in a], [f.result() for f in b]

    return compare_all([q], ask_both)[0]
