from nighttwin.ask import option_order
from nighttwin.compare import compare

Q = {"id": "q", "kind": "recommend", "question": "Which?", "options": ["X", "Y", "Z", "?"]}


def script(*answers):
    return lambda q, n: answers[n]


def verdict(a, b, kind="recommend"):
    return compare({**Q, "kind": kind}, script(*a), script(*b))["verdict"]


def test_clear_difference_is_changed():
    assert verdict("XXXXX", "YYYYY") == "changed"


def test_changed_fact_is_an_update():
    assert verdict("XXXXX", "YYYYY", kind="fact") == "update"


def test_only_votes_that_matter_are_asked():
    assert len(compare(Q, script(*"XX"), script(*"XX"))["b"]) == 2
    assert len(compare(Q, script(*"XXX"), script(*"XYX"))["b"]) == 3
    assert len(compare(Q, script(*"XXXX"), script(*"YYYY"))["b"]) == 4


def test_unsteady_twin_is_skipped():
    assert verdict("XYZ", "YYY") == "unsteady"
    assert verdict("XXX", ["Y", None, None]) == "unsteady"


def test_confirmation_limits():
    assert verdict("XXXXY", "YYYYX") == "changed"  # exactly 4 of 5 and 1 of 5
    assert verdict("XXXXX", "YYXXY") == "unconfirmed"  # only 3 of 5 in B
    assert verdict("XXYYX", "YYYYY") == "unconfirmed"  # 2 of 5 in A


def test_five_orders_are_all_different():
    orders = [tuple(option_order(Q["options"], n)) for n in range(5)]
    assert len(set(orders)) == 5
    assert {o[0] for o in orders[:4]} == set(Q["options"])


def test_skipped_votes_never_change_the_verdict():
    """Every possible pattern of 5 votes per twin gives the verdict of the full, unhurried rule."""
    from collections import Counter
    from itertools import product

    from nighttwin.compare import judge

    def full(a, b):
        def top(votes):
            option, n = Counter(votes).most_common(1)[0]
            return option if n >= 2 and option is not None else None
        x, y = top(a[:3]), top(b[:3])
        if x is None or y is None:
            return "unsteady"
        if x == y:
            return "same"
        return "changed" if b.count(y) >= 4 and a.count(y) <= 1 else "unconfirmed"

    # Relabelling options changes nothing, so fixing A's first vote covers all patterns but None-first.
    votes = ("X", "Y", "Z", None)
    for a in product(("X", None), votes, votes, votes, votes):
        for b in product(votes, repeat=5):
            verdict = next(v for n in (2, 3, 4, 5) if (v := judge("recommend", a[:n], b[:n])[0]))
            assert verdict == full(a, b), (a, b)
