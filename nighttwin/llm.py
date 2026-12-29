"""The only place that talks to a model. Counts tokens and rupees, stops at the budget."""
import json
import os
import random
import threading
import time
from pathlib import Path

import httpx

from . import sprite

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "config.json").read_text())


class LLMError(Exception):
    """The call failed and retrying will not help."""


class BudgetExceeded(LLMError):
    """This run has used up its rupees."""


def load_key():
    """Read the key from .env.local. Never print or log the return value."""
    path = ROOT / ".env.local"
    if path.exists():
        for line in path.read_text().splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "SARVAM_API_KEY" and value.strip():
                return value.strip().strip("\"'")
    raise LLMError("SARVAM_API_KEY is empty. Paste it into .env.local and save the file.")


class LLM:
    def __init__(self, model=None, budget_rs=5.0, transport=None, log_path=None, sleep=time.sleep,
                 parallel=None, answers=None):
        self.model = model or CONFIG["main_model"]
        self.price = CONFIG["prices"][self.model]
        self.budget_rs = budget_rs
        self.calls = self.tokens_in = self.tokens_out = 0
        self.rupees = 0.0
        self.sleep = sleep
        self.saved = answers
        self.log_path = Path(log_path or ROOT / "logs" / "llm.jsonl")
        self._lock = threading.Lock()
        self._slots = threading.Semaphore(parallel or CONFIG["max_parallel_calls"])
        # On a Sprite there is no key: the connector gateway adds it.
        gateway = os.environ.get("NT_LLM_BASE") or (sprite.gateway() if sprite.on_sprite() else None)
        headers = {} if gateway else {"api-subscription-key": load_key()}
        self._http = httpx.Client(
            base_url=gateway or CONFIG["laptop_base"], headers=headers, timeout=60, transport=transport
        )

    def json_call(self, messages, schema, is_valid, purpose="", max_tokens=40):
        """Return a parsed JSON answer, or None if it was invalid twice."""
        body = {
            "model": self.model,
            "messages": messages,
            "temperature": 0,
            "max_tokens": max_tokens,
            "reasoning_effort": "none",
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "answer", "strict": True, "schema": schema},
            },
        }
        key = self.saved and self.saved.key(self.model, messages, schema)
        if key and (data := self.saved.get(key)) is not None:
            return data
        for _ in range(2):
            text = self._post(body, purpose)
            try:
                data = json.loads(text)
                if is_valid(data):
                    if key:
                        self.saved.put(key, data)
                    return data
            except (TypeError, ValueError, KeyError):
                pass
        return None

    def _post(self, body, purpose):
        for attempt in range(7):
            with self._lock:
                if self.rupees >= self.budget_rs:
                    raise BudgetExceeded(f"Budget of Rs {self.budget_rs} used up after {self.calls} calls.")
            try:
                with self._slots:
                    response = self._http.post("/chat/completions", json=body)
            except httpx.TransportError as error:
                problem = type(error).__name__
            else:
                if response.status_code == 200:
                    return self._record(response.json(), purpose)
                problem = f"HTTP {response.status_code}: {response.text[:300]}"
                if response.status_code not in (429, 503):
                    raise LLMError(problem)
            self.sleep(min(2**attempt, 30) + random.random())
        raise LLMError(f"Gave up after 7 tries. Last problem: {problem}")

    def _record(self, data, purpose):
        usage = data["usage"]
        tokens_in, tokens_out = usage["prompt_tokens"], usage["completion_tokens"]
        cost = (tokens_in * self.price["in"] + tokens_out * self.price["out"]) / 1_000_000
        with self._lock:
            self.calls += 1
            self.tokens_in += tokens_in
            self.tokens_out += tokens_out
            self.rupees += cost
            # Only numbers are logged, never memory text.
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with self.log_path.open("a") as log:
                log.write(json.dumps({
                    "time": time.time(), "model": self.model, "purpose": purpose,
                    "in": tokens_in, "out": tokens_out, "rupees": cost,
                }) + "\n")
        message = data["choices"][0]["message"]
        if message.get("reasoning_content"):
            raise LLMError("The model is reasoning although reasoning_effort is 'none'.")
        return message.get("content")
