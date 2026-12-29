import json

import httpx
import pytest

from nighttwin.ask import ask
from nighttwin.llm import LLM, BudgetExceeded, LLMError

Q = {"id": "q", "kind": "recommend", "question": "Which?", "options": ["X", "Y", "Z"]}


def reply(content, **extra):
    return httpx.Response(200, json={
        "usage": {"prompt_tokens": 1000, "completion_tokens": 100},
        "choices": [{"message": {"content": content, **extra}}],
    })


@pytest.fixture
def make(monkeypatch, tmp_path):
    monkeypatch.setenv("NT_LLM_BASE", "http://fake.test")

    def build(replies, **kw):
        seen, queue = [], list(replies)

        def handle(request):
            seen.append(request)
            return queue.pop(0)

        llm = LLM(transport=httpx.MockTransport(handle), log_path=tmp_path / "log.jsonl",
                  sleep=lambda s: None, **kw)
        return llm, seen
    return build


def test_letter_is_mapped_back_through_the_order(make):
    llm, _ = make([reply('{"answer":"A"}'), reply('{"answer":"A"}')])
    assert ask(llm, [], Q, 0) == "X"
    assert ask(llm, [], Q, 1) == "Y"


def test_invalid_answer_is_retried_once(make):
    llm, seen = make([reply("oops"), reply('{"answer":"B"}')])
    assert ask(llm, [], Q, 0) == "Y"
    llm, seen = make([reply("oops"), reply('{"answer":"Q"}')])
    assert ask(llm, [], Q, 0) is None and len(seen) == 2


def test_429_and_503_are_retried_but_401_is_not(make):
    llm, seen = make([httpx.Response(429), httpx.Response(503), reply('{"answer":"C"}')])
    assert ask(llm, [], Q, 0) == "Z" and llm.calls == 1
    llm, seen = make([httpx.Response(401)])
    with pytest.raises(LLMError):
        ask(llm, [], Q, 0)
    assert len(seen) == 1


def test_cost_is_counted_and_budget_stops_the_run(make):
    llm, _ = make([reply('{"answer":"A"}')], budget_rs=0.01)
    ask(llm, [], Q, 0)
    assert llm.rupees == pytest.approx(0.0125)  # 1000 x Rs 10 + 100 x Rs 25, per million
    with pytest.raises(BudgetExceeded):
        ask(llm, [], Q, 0)


def test_hidden_reasoning_is_an_error(make):
    llm, _ = make([reply('{"answer":"A"}', reasoning_content="hmm")])
    with pytest.raises(LLMError):
        ask(llm, [], Q, 0)


def test_gateway_gets_no_key_and_log_has_no_memory_text(make):
    llm, seen = make([reply('{"answer":"A"}')])
    ask(llm, ["my secret memory"], Q, 0)
    assert "api-subscription-key" not in seen[0].headers
    assert json.loads(seen[0].content)["temperature"] == 0
    assert "secret" not in llm.log_path.read_text()
