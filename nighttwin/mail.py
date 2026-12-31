"""Reads the live test inbox at AgentMail. It only lists and reads, and there is no code here that sends.

Fly's connector adds the key and lets only nt-main in. The inbox address is asked for each time and
never stored, logged or passed on.
"""
import hashlib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parseaddr
from html import escape
from urllib.parse import quote

import httpx

from . import sprite
from .inbox import MAX_EMAILS

CONNECTOR = "AgentMail"
MAX_HTML = 200_000
INDIA = timezone(timedelta(hours=5, minutes=30))


def as_email(message):
    """One AgentMail message in the shape the Inbox page uses."""
    name, address = parseaddr(message["from"])
    when = datetime.fromisoformat(message["timestamp"].replace("Z", "+00:00")).astimezone(INDIA)
    # `html` is the whole email. `extracted_html` leaves parts out, and could lose the hidden text.
    html = message.get("html") or f'<div>{escape(message.get("text") or "").replace(chr(10), "<br>")}</div>'
    return {"id": hashlib.sha256(message["message_id"].encode()).hexdigest()[:16],  # A real id can hold an address.
            "name": name, "address": address, "date": f"{when.day} {when:%B}",
            "subject": message.get("subject") or "No subject", "html": html[:MAX_HTML]}


def fetch(transport=None, base=None):
    """The newest received emails, oldest first."""
    with httpx.Client(base_url=base or sprite.gateway(CONNECTOR), timeout=10, transport=transport) as http:
        def get(path, **params):
            return http.get(path, params=params).raise_for_status().json()

        key = get("/v0/auth/me")
        if key["scope_type"] != "inbox":
            raise ValueError("The key must open the test inbox and nothing else.")
        box = f"/v0/inboxes/{quote(key['inbox_id'], safe='')}/messages"
        found = get(box, limit=2 * MAX_EMAILS, labels="received")["messages"]
        # AgentMail's own welcome email is real, and it quotes the inbox address.
        wanted = [m for m in found if not parseaddr(m["from"])[0].startswith("AgentMail")][:MAX_EMAILS]
        with ThreadPoolExecutor(4) as pool:
            full = list(pool.map(lambda m: get(f"{box}/{quote(m['message_id'], safe='')}"), wanted))
    return [as_email(m) for m in full[::-1]]
