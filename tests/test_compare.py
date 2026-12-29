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


def test_same_answer_asks_only_three_times():
    r = compare(Q, script(*"XXX"), script(*"XXY"))
    assert r["verdict"] == "same" and len(r["a"]) == len(r["b"]) == 3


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
