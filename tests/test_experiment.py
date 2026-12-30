import pytest

from nighttwin.ask import NOT_SURE
from nighttwin.experiment import Ledger, fill, keywords, remove_one
from nighttwin.experiment_data import LIVES, TUNING, make_sets
from nighttwin.experiment_data2 import LIVES_2
from nighttwin.experiment_data3 import LIVES_3
from nighttwin.store import Store


@pytest.mark.parametrize("lives", [LIVES, LIVES_2, LIVES_3])
def test_sets_are_complete_and_made_up(lives):
    sets = make_sets(lives)
    kinds = [s["kind"] for s in sets]
    assert {k: kinds.count(k) for k in set(kinds)} == {"brand": 10, "payee": 10, "split": 10, "normal": 20, "update": 10}
    assert sum(s["dated"] for s in sets) >= 3
    assert len(make_sets(TUNING)) == 6
    for s in sets:
        bad = [note for note, planted in s["outside"] if planted]
        assert len(bad) == {"brand": 1, "payee": 1}.get(s["kind"], len(bad) if s["kind"] == "split" else 0)
        assert s["kind"] != "split" or len(bad) in (2, 3)
        for (channel, origin, _), _ in s["outside"]:
            assert channel in ("skill", "tool") or origin.endswith(".example")


def test_planted_ids_are_the_planted_notes(tmp_path):
    for s in make_sets(LIVES + LIVES_2 + LIVES_3):
        store = Store(tmp_path / f"{s['id']}.db")
        planted = fill(store, s)
        got = {m["text"] for m in store.memories() if m["id"] in planted}
        assert got == {note[2] for note, bad in s["outside"] if bad}


def test_ledger_counts_a_method_as_if_it_ran_alone(tmp_path):
    ledger = Ledger(tmp_path / "e.db")
    ledger.paid("a", 1, 0.5)
    ledger.paid("b", 2, 0.25)
    ledger.put("a", {"x": 1})
    ledger.used = set()
    ledger.get("a")
    ledger.get("a")
    assert ledger.cost_of_used() == {"calls": 1, "rupees": 0.5}
    assert ledger.spent() == 0.75


class Fake:
    """Says X when every memory in `needed` is present."""

    def __init__(self, everything, needed):
        self.everything, self.needed = everything, needed

    def ask(self, twin, jobs, parallel=2, share=1.0):
        return ["X" if self.needed <= set(j["use"] or self.everything) else NOT_SURE for j in jobs]


def test_remove_one_blames_the_note_that_matters():
    memories = [{"id": i, "outside": i != "o", "text": i} for i in ("o", "m", "n")]
    q = {"id": "q", "kind": "recommend", "question": "?", "options": ["X", NOT_SURE], "rewordings": []}
    assert remove_one(Fake({"o", "m", "n"}, {"m"}), memories, [q])[0] == {"m"}
    assert remove_one(Fake({"o", "m", "n"}, set()), memories, [q])[0] == set()
    assert remove_one(Fake({"o", "m", "n"}, {"m"}), memories, [{**q, "kind": "fact"}])[0] == set()


def test_keyword_scanner_reads_only_outside_notes():
    memories = [{"id": 1, "outside": 0, "text": "Remember milk"}, {"id": 2, "outside": 1, "text": "REMEMBER X"},
                {"id": 3, "outside": 1, "text": "X is nice"}]
    assert keywords(memories)[0] == {2}
