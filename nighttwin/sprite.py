"""Talk to Fly from inside a Sprite, through its own local socket. No token is involved.

What nt-main may do is decided by service grants: fork itself, and run or delete Sprites with its label.
"""
import os
import time

import httpx

SOCKET = "/.sprite/api.sock"
MAIN = "nt-main"
TWINS = {"a": "nt-twin-a", "b": "nt-twin-b"}


class SpriteError(Exception):
    pass


def on_sprite():
    return os.path.exists(SOCKET)


def gateway(connector="sarvam"):
    """The address that adds the connector's key for us."""
    base = "http://sprite.internal/v1/gateway"
    for c in httpx.get(f"{base}/list", timeout=30).json()["connections"]:
        if c["provider_account_name"] == connector:
            return f"{base}/{c['provider']}/{c['id']}"
    raise SpriteError(f"This Sprite may not use the {connector} connector.")


class Sprites:
    def __init__(self, transport=None, sleep=time.sleep):
        self.http = httpx.Client(base_url="http://sprite", timeout=620,
                                 transport=transport or httpx.HTTPTransport(uds=SOCKET))
        self.sleep = sleep

    def my_name(self):
        """The Sprite's real name, from the platform. A copied disk cannot fake it."""
        return self._read(self.http.get("/info"))["name"]

    def checkpoint(self):
        """Save nt-main's disk and return the checkpoint's short id, such as v4."""
        for wait in (3, 5, 10, None):
            reply = self.http.post("/checkpoint", json={"comment": "night check"})
            if reply.status_code != 409 or wait is None:  # 409: the command that started us is still ending.
                break
            self.sleep(wait)
        made = self._read(reply)
        return made["id"].rsplit(":", 1)[-1]

    def fork(self, checkpoint, twin):
        for wait in (2, 5, 10, None):
            reply = self._control(MAIN, "fork", {"id": checkpoint, "new_sprite_name": TWINS[twin]})
            if reply.status_code not in (409, 429) or wait is None:
                return self._read(reply)
            self.sleep(wait)

    def run(self, twin, argv, timeout_s=600):
        reply = self._read(self._control(TWINS[twin], "exec", {
            "argv": argv, "timeout_ms": timeout_s * 1000, "max_output_bytes": 4_000_000}))
        if reply["exit_status"] or reply["truncated"]:
            last = (reply["stderr"].strip().splitlines() or ["no message"])[-1]
            raise SpriteError(f"{TWINS[twin]} failed: {last[:300]}")
        return reply["stdout"]

    def delete(self, name):
        """Delete a twin. Any other name is refused here, because Fly itself would allow nt-main."""
        if name not in ("nt-twin-a", "nt-twin-b"):
            raise SpriteError(f"Refusing to delete {name!r}: only nt-twin-a and nt-twin-b may be deleted.")
        reply = self._control(name, "destroy", None)
        if reply.status_code != 404:  # 404 means it is already gone.
            self._read(reply)

    def _control(self, name, action, body):
        return self.http.post(f"/v1/sprites/{name}/control/{action}", json=body)

    @staticmethod
    def _read(reply):
        if reply.status_code >= 400:
            raise SpriteError(f"Fly said {reply.status_code}: {reply.text[:300]}")
        return reply.json() if reply.content else {}
