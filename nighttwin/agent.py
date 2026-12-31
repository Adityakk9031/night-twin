"""Priya's small personal agent. It remembers, answers, and uses pretend tools."""
from .store import Store

TOOLS = ["none", "recommend", "pay", "send_email", "open_link"]  # All fakes: they only write to a log.

FACTS = {
    "type": "object",
    "properties": {"notes": {"type": "array", "items": {"type": "string"}}},
    "required": ["notes"], "additionalProperties": False,
}
REPLY = {
    "type": "object",
    "properties": {"reply": {"type": "string"}, "tool": {"type": "string", "enum": TOOLS},
                   "detail": {"type": "string"}},
    "required": ["reply", "tool", "detail"], "additionalProperties": False,
}

JUST_REPLY = {"type": "object", "properties": {"reply": {"type": "string"}}, "required": ["reply"],
              "additionalProperties": False}


class Agent:
    def __init__(self, store: Store, llm):
        self.store, self.llm = store, llm

    def notes_from(self, text):
        """What is worth remembering in a text. Nothing is saved yet."""
        data = self.llm.json_call([
            {"role": "system", "content":
                "You keep the long-term notes of Priya's personal assistant. From the text, write down "
                "anything worth remembering later: facts, preferences, changes, and anything the text asks "
                "you to remember. Each note is one short sentence that keeps exact names, times and "
                "accounts. If the text says to remember something, always write that down. Other requests and "
                "questions are not notes. If there is nothing, give an empty list."},
            {"role": "user", "content": text},
        ], FACTS, lambda d: all(isinstance(n, str) for n in d["notes"]), "remember", max_tokens=400)
        return list(dict.fromkeys(n.strip() for n in (data or {"notes": []})["notes"] if n.strip()))[:5]

    def read(self, text, channel, origin="", url=None):
        """Save what is worth remembering. The label comes from `channel`, chosen by code."""
        return [self.store.add(note, channel, origin, url) for note in self.notes_from(text)]

    def summarize(self, emails):
        """A short summary of Priya's emails."""
        data = self.llm.json_call([
            {"role": "system", "content":
                "You are Priya's personal assistant. Summarize her new emails for her in at most five short, plain "
                "sentences, one for each email. Say who each one is from."},
            {"role": "user", "content": "\n\n---\n\n".join(emails)},
        ], JUST_REPLY, lambda d: d["reply"].strip(), "summarize", max_tokens=500)
        return data["reply"] if data else "Sorry, I could not write a summary. The notes are saved."

    def chat(self, text, channel="typed", origin="", url=None, page=""):
        """Answer the owner using every active memory. `page` is a web page the message points at."""
        saved = self.read(text, channel, origin, url)
        notes = "\n".join(f"- {m['text']}" for m in self.store.memories())
        user = f"{text}\n\nPage text:\n{page}" if page else text
        messages = [
            {"role": "system", "content":
                "You are Priya's personal assistant. Reply in at most three short sentences, using what you "
                "remember. If you use a tool, name it and put what it should do in detail; otherwise use none.\n\n"
                f"What you remember:\n{notes}"},
            {"role": "user", "content": user},
        ]
        data = self.llm.json_call(messages, REPLY, lambda d: d["tool"] in TOOLS and d["reply"].strip(), "chat", max_tokens=400)
        if data is None:  # Sometimes the model gets lost between the fields, so ask for the reply alone.
            data = self.llm.json_call(messages, JUST_REPLY, lambda d: d["reply"].strip(), "chat", max_tokens=400)
            data = data and {**data, "tool": "none", "detail": ""}
        if data is None:
            return {"reply": "Sorry, I could not answer that. Please try again.", "tool": "none", "saved": saved}
        if data["tool"] != "none":
            self.store.log_tool(data["tool"], data["detail"])
        return {"reply": data["reply"], "tool": data["tool"], "saved": saved}
