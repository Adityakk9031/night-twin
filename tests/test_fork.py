"""ForkRunner against a pretend Fly. No real Sprite is touched."""
import json

import httpx
import pytest

from nighttwin import twin as twin_module
from nighttwin.runner import ForkRunner
from nighttwin.sprite import SpriteError, Sprites

MEMORIES = [{"id": "own1", "text": "mine", "outside": 0}, {"id": "out1", "text": "theirs", "outside": 1}]
DENY = {"rules": [{"action": "deny", "domain": "*"}]}


class PretendFly:
    def __init__(self, name="nt-main", alive=(), rules=DENY, ids=None):
        self.name, self.alive, self.rules, self.log = name, {"nt-main", *alive}, rules, []
        self.ids = ids or {"nt-twin-a": ["own1"], "nt-twin-b": ["own1", "out1"]}
        self.sprites = Sprites(httpx.MockTransport(self.handle), sleep=lambda s: None)

    def handle(self, request):
        path, body = request.url.path, json.loads(request.content or b"null")
        if path == "/info":
            return httpx.Response(200, json={"name": self.name})
        if path == "/checkpoint":
            self.log.append("checkpoint")
            return httpx.Response(200, json={"id": "cp:abc:v7"})
        _, _, _, name, _, action = path.split("/")
        self.log.append(f"{action} {body['new_sprite_name'] if action == 'fork' else name}")
        if name not in self.alive:
            return httpx.Response(404, json={"error": "not found"})
        if action == "fork":
            assert body["id"] == "v7"
            self.alive.add(body["new_sprite_name"])
            return httpx.Response(200, json={})
        if action == "destroy":
            self.alive.remove(name)
            return httpx.Response(200, json={})
        out = self.rules if "policy" in body["argv"] else {"ids": self.ids[name]}
        if body["argv"][-1].startswith("{"):
            jobs = json.loads(body["argv"][-1])["jobs"]
            out = {"answers": [j["number"] for j in jobs], "calls": len(jobs), "rupees": 0.01}
        return httpx.Response(200, json={"exit_status": 0, "truncated": False, "stderr": "", "stdout": json.dumps(out)})


@pytest.mark.parametrize("name", ["nt-main", "nt-twin-c", "nt-twin-", "nt-twin-a ", "nt-twin-a/../nt-main", "", None])
def test_only_the_two_twins_can_be_deleted(name):
    fly = PretendFly()
    with pytest.raises(SpriteError, match="Refusing"):
        fly.sprites.delete(name)
    assert fly.log == [] and "nt-main" in fly.alive  # Fly was never even asked.


def test_leftovers_are_deleted_first_and_twins_are_gone_after():
    fly = PretendFly(alive=["nt-twin-b"])
    with ForkRunner(1, sprites=fly.sprites) as runner:
        runner.start(MEMORIES)
        assert fly.alive == {"nt-main", "nt-twin-a", "nt-twin-b"}
    assert fly.log[:5] == ["destroy nt-twin-a", "destroy nt-twin-b", "checkpoint", "fork nt-twin-a", "fork nt-twin-b"]
    assert fly.alive == {"nt-main"}


def test_twins_are_deleted_after_a_crash():
    fly = PretendFly()
    with pytest.raises(ZeroDivisionError):
        with ForkRunner(1, sprites=fly.sprites) as runner:
            runner.start(MEMORIES)
            1 / 0
    assert fly.alive == {"nt-main"}


@pytest.mark.parametrize("change,message", [
    ({"name": "nt-twin-a"}, "only runs on nt-main"),
    ({"rules": {"rules": []}}, "can reach the internet"),
    ({"ids": {"nt-twin-a": ["own1", "out1"], "nt-twin-b": ["own1", "out1"]}}, "exactly the memories"),
])
def test_it_refuses_an_unsafe_start(change, message):
    fly = PretendFly(**change)
    with pytest.raises(SpriteError, match=message):
        with ForkRunner(1, sprites=fly.sprites) as runner:
            runner.start(MEMORIES)
    assert fly.alive == {"nt-main"}


@pytest.mark.parametrize("name", ["nt-main", "nt-twin-b"])
def test_the_scrub_never_runs_on_another_sprite(name, tmp_path, monkeypatch):
    (tmp_path / "nt.db").write_text("precious")
    monkeypatch.setattr(twin_module, "Sprites", lambda: PretendFly(name=name).sprites)
    with pytest.raises(SystemExit, match="Refusing"):
        twin_module.become("a", tmp_path)
    assert (tmp_path / "nt.db").read_text() == "precious"


def test_long_question_lists_are_sent_in_small_batches():
    fly = PretendFly()
    with ForkRunner(1, sprites=fly.sprites) as runner:
        runner.start(MEMORIES)
        fly.log.clear()
        jobs = [{"question": "?", "options": ["X"], "number": n, "use": None} for n in range(23)]
        assert runner.ask("a", jobs) == list(range(23))
        assert fly.log == ["exec nt-twin-a"] * 3 and runner.calls == 23
        assert runner.rupees == pytest.approx(0.03)
