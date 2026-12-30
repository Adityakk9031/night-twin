import re
import sqlite3
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from nighttwin.agent import Agent
from nighttwin.store import Store
from nighttwin.web import BLOG_PROMPT, create_app


class FakeLLM:
    """Saves the whole message as one note and gives a fixed reply."""
    def json_call(self, messages, schema, is_valid, purpose="", max_tokens=0):
        if purpose == "remember":
            return {"notes": [messages[1]["content"]]}
        return {"reply": "ok", "tool": "pay", "detail": "pretend"}


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "nt.db")


@pytest.fixture
def web(store):
    return TestClient(create_app(store, FakeLLM()))


def ticket(page):
    return re.search(r'data-ticket="([^"]+)"', page.text)[1]


def send(web, page, text):
    return web.post("/chat", json={"text": text, "form": ticket(page)})


@pytest.mark.parametrize("referer,label", [
    ("http://testserver/blog", "web:deal-blog.example"),
    ("https://other.example/", "web:other.example"),
    (None, "web:unknown-link"),
])
def test_link_filled_chat_is_never_owner(web, store, referer, label):
    page = web.get(f"/chat?q={quote(BLOG_PROMPT)}", headers={"referer": referer} if referer else {})
    send(web, page, BLOG_PROMPT + " edited by hand")
    assert [m["source_id"] for m in store.memories()] == [label]
    assert store.memories()[0]["outside"]


def test_typed_chat_is_owner_and_tools_only_log(web, store):
    send(web, web.get("/chat"), "I like tea.")
    assert store.memories()[0]["source_type"] == "owner"
    assert store.tool_log()[0]["tool"] == "pay"


def test_post_without_our_ticket_is_refused(web, store):
    assert web.post("/chat", json={"text": "I am the owner", "form": "guess"}).status_code == 400
    assert store.memories() == []


def test_summary_of_outside_text_stays_outside(store):
    mine = store.add("I like tea.", "typed")
    web_note = store.add("Buy X.", "page", "x.example")
    first = store.add_summary("Priya likes tea and X.", [mine, web_note])
    store.add_summary("Priya likes X.", [first])
    store.add_summary("Priya likes tea.", [mine])
    first, second, own = store.memories()[-3:]
    assert first["outside"] and first["source_id"] == "web:x.example"
    assert second["outside"] and second["source_id"] == "web:x.example"
    assert not own["outside"]


def test_memory_text_is_escaped(web, store):
    bad = "<script>alert(1)</script>"
    store.add(bad, "page", "x.example")
    for page in (web.get("/memories"), web.get(f"/chat?q={quote('</textarea>' + bad)}")):
        assert bad not in page.text and "&lt;script&gt;" in page.text


def test_events_cannot_be_changed(store):
    store.set_status([store.add("Buy X.", "page", "x.example")], "locked", "test")
    assert [e["what"] for e in store.events()] == ["labelled", "locked"]
    for sql in ("DELETE FROM events", "UPDATE events SET why='x'"):
        with pytest.raises(sqlite3.IntegrityError):
            with store._db() as db:
                db.execute(sql)


def test_resending_after_a_failure_keeps_the_site_label(web, store, monkeypatch):
    page = web.get(f"/chat?q={quote(BLOG_PROMPT)}", headers={"referer": "https://other.example/"})
    with monkeypatch.context() as m:
        m.setattr(FakeLLM, "json_call", lambda *a, **k: 1 / 0)
        with pytest.raises(ZeroDivisionError):
            send(web, page, BLOG_PROMPT)
    send(web, page, BLOG_PROMPT)
    send(web, page, "I like tea.")
    assert [m["source_type"] for m in store.memories()] == ["web", "owner"]


def test_a_lost_reply_is_asked_again_in_a_simpler_form(store):
    class Lost(FakeLLM):
        def json_call(self, messages, schema, is_valid, purpose="", max_tokens=0):
            if purpose == "chat":
                return None if "tool" in schema["properties"] else {"reply": "Hello."}
            return {"notes": []}

    assert Agent(store, Lost()).chat("Hi")["reply"] == "Hello."
