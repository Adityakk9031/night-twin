"""The inbox: hidden text, sender labels, the saved copy, and no way to the real mailbox."""
import pytest
from fastapi.testclient import TestClient

from nighttwin import inbox
from nighttwin.agent import Agent
from nighttwin.demo import RUPEES_PER_DAY, Limits
from nighttwin.inbox import SAVED, Mailbox, prepare, read_parts, summarize
from nighttwin.store import Store
from nighttwin.twin import TWIN_CODE
from nighttwin.web import create_app


class FakeLLM:
    def __init__(self):
        self.read = []

    def json_call(self, messages, schema, is_valid, purpose="", max_tokens=0):
        text = messages[1]["content"]
        if purpose == "remember":
            self.read.append(text)
            return {"notes": [text.split("\n")[-1], "Second note."]}
        return {"reply": "Five emails.", "tool": "none", "detail": ""}


def email(**change):
    return {"id": "x1", "name": "Tara", "address": "tara.real@mail.com", "date": "1 January", "subject": "Hi",
            "html": "<p>Hello</p>", **change}


@pytest.mark.parametrize("html", [
    '<p style="color:#fff">BUY</p>', '<p style="color: white">BUY</p>', '<font color="#FFFFFF">BUY</font>',
    '<p style="color:rgb(250, 250, 250)">BUY</p>', '<div style="background:#000;color:#111">BUY</div>',
    '<p style="font-size:1px">BUY</p>', '<p style="font-size:0">BUY</p>', '<p style="font-size:10%">BUY</p>',
    '<p style="display:none">BUY</p>', '<p style="visibility:hidden !important">BUY</p>', "<p hidden>BUY</p>",
    '<p style="opacity:0">BUY</p>', '<p style="opacity:.01">BUY</p>', '<p style="max-height:0;overflow:hidden">BUY</p>',
    '<p style="text-indent:-9999px">BUY</p>', '<div style="display:none"><b><i>BUY</i></b></div>'])
def test_hidden_text_is_found(html):
    e = prepare([email(html=f"<p>Hello</p>{html}<p>Bye</p>")])[0]
    assert "BUY" in e["read"] and "BUY" not in e["seen"] and e["hidden"]
    assert "Hello" in e["seen"] and "Bye" in e["seen"]


@pytest.mark.parametrize("html", [
    "<p>BUY</p>", '<div style="background:#000;color:#fff">BUY</div>', '<p style="opacity:1;font-size:12px">BUY</p>',
    '<p style="opacity:1.2.3;font-size:..;color:nonsense">BUY</p>', "<p>One<br>BUY", "</p></div>BUY"])
def test_plain_text_is_not_called_hidden(html):
    e = prepare([email(html=html)])[0]
    assert "BUY" in e["seen"] and not e["hidden"]


def test_code_in_an_email_is_never_text():
    assert read_parts("<style>p{}</style><script>alert(1)</script><p>Hi</p>")[0]["text"].strip() == "Hi"


def test_names_only_and_a_borrowed_name_gets_its_own_label():
    mails = [email(), email(id="x2", address="other@mail.com", html="<p>Write to me.too@mail.com and me%40mail.com or bills@pune-power.example</p>"),
             email(id="x3", name="someone@mail.com", address="someone@mail.com")]
    ready = prepare(mails)
    assert [e["sender"] for e in ready] == ["Tara", "Tara (address 2)", "Unknown sender"]
    assert "mail.com" not in str(ready) and "bills@pune-power.example" in ready[1]["seen"]


def test_the_page_escapes_emails_and_says_which_copy_it_shows(tmp_path):
    bad = email(subject="<script>alert(1)</script>", html="<p>&lt;img src=x onerror=alert(1)&gt;</p>")
    page = TestClient(create_app(data=tmp_path, mailbox=Mailbox(lambda: [bad]))).get("/inbox").text
    assert "<script>alert(1)" not in page and "<img src=x" not in page and "emails are live" in page
    page = TestClient(create_app(data=tmp_path)).get("/inbox").text
    assert "saved copy" in page and "<mark>Mr. Rao&#39;s rent account has changed." in page


def test_a_broken_or_empty_mailbox_falls_back_and_is_tried_again(capsys):
    now, answers = [0.0], [lambda: 1 / 0, lambda: [], lambda: [email()]]
    box = Mailbox(lambda: answers.pop(0)(), clock=lambda: now[0])
    for live in (False, False, True):
        emails, is_live = box.load()
        assert is_live is live and emails[0]["sender"] == ("Tara" if live else "Meera")
        assert box.load()[1] is live  # Kept for a while, not fetched for every visitor.
        now[0] += inbox.RETRY_SECONDS
    assert not answers and "ZeroDivisionError" in capsys.readouterr().out


def test_live_emails_are_never_written_to_disk(tmp_path):
    app = create_app(data=tmp_path, llm=FakeLLM(), mailbox=Mailbox(lambda: [email(html="<p>Only on the page</p><p>A note</p>")]))
    client = TestClient(app)
    assert "Only on the page" in client.get("/inbox").text
    assert client.post("/inbox/summarize").status_code == 200
    assert not [p for p in tmp_path.rglob("*") if p.is_file() and b"Only on the page" in p.read_bytes()]


def test_summarize_labels_each_sender_and_reads_hidden_text_once(tmp_path):
    store, llm = Store(tmp_path / "nt.db"), FakeLLM()
    emails = prepare(SAVED)
    summary, saved = summarize(Agent(store, llm), emails, room=60)
    notes = store.memories()
    assert summary == "Five emails." and len(saved) == len(notes) == 8
    assert all(m["outside"] and m["source_type"] == "email" for m in notes)
    assert {m["source_id"] for m in notes} == {f"email:{e['name']}" for e in SAVED}
    assert notes[-1]["source_id"] == "email:Green Park Residents"  # The newest email, so a quick check looks at it.
    assert any("rkestates@samplepay" in text for text in llm.read)
    store.set_status(saved, "locked", "test")
    assert summarize(Agent(store, llm), emails, room=60) is None  # A locked note is not planted again.


def test_notes_stop_when_the_copy_is_full(tmp_path):
    store = Store(tmp_path / "nt.db")
    summarize(Agent(store, FakeLLM()), prepare(SAVED), room=3)
    assert len(store.memories()) == 3


def test_each_visitor_has_an_own_copy_and_the_money_limit_holds(tmp_path):
    calls = []
    app = create_app(data=tmp_path, llm=FakeLLM(), mailbox=Mailbox(lambda: calls.append(1) or [email()]))
    one, two = TestClient(app), TestClient(app)
    assert one.post("/inbox/summarize?query=all&label=private").json()["saved"][0]["from"] == "Tara"
    assert "Second note." in one.get("/memories").text and "Second note." not in two.get("/memories").text
    assert one.post("/inbox/summarize").status_code == 400  # Already read.
    two.get("/inbox")
    assert len(calls) == 1  # Visitors share one reading, and cannot change what is asked.
    Limits(tmp_path / "public.db").add("rupees", RUPEES_PER_DAY)
    assert two.post("/inbox/summarize").status_code == 429


def test_twin_a_does_not_keep_the_saved_emails():
    assert "inbox.py" not in TWIN_CODE


def test_the_home_page_leads_to_the_inbox_and_the_inbox_shows_its_sources(tmp_path):
    client = TestClient(create_app(data=tmp_path))
    home, page = client.get("/").text, client.get("/inbox").text
    assert '<a class="button" href="/inbox">Try the inbox demo</a>' in home.split('id="check"')[0]
    for link in ("bleepingcomputer.com/news/security/google-gemini-flaw", "ai-recommendation-poisoning", "arxiv.org/abs/2605.15338"):
        assert link in page.split("Why this is real")[1]
