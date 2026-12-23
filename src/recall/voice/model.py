"""OpenAI-compatible chat completions transport. No tools or credentials in prompts."""

import json
import os
import re
from collections.abc import Iterator
from datetime import date
from typing import Any, Literal

import httpx
from pydantic import BaseModel, ConfigDict

from recall.domain.travel import Decision, Trip
from recall.memory.policy import extract
from recall.providers.mock import Call, Mock
from recall.timing import mark


class Preference(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slot: str
    content: str
    operation: Literal["ADD", "DELETE", "NOOP"]


class Remote(Mock):
    def __init__(self, client: httpx.Client | None = None):
        self.http = client or httpx.Client(timeout=6)
        self.url = os.environ["RECALL_LLM_URL"]
        self.model = os.environ["RECALL_LLM_MODEL"]

    def tokens(self, instruction: str, data: Any) -> Iterator[str]:
        mark("llm_start")
        key = os.getenv("RECALL_LLM_KEY")
        with self.http.stream(
            "POST",
            self.url,
            headers={"Authorization": "Bearer " + key} if key else {},
            json={
                "model": self.model,
                "temperature": 0,
                "stream": True,
                "max_tokens": 400,
                "messages": [
                    {"role": "system", "content": instruction},
                    {"role": "user", "content": json.dumps(data)},
                ],
            },
        ) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                if not line.startswith("data:"):
                    continue
                if line[5:].strip() == "[DONE]":
                    break
                delta = json.loads(line[5:])["choices"][0]["delta"].get("content")
                if delta:
                    mark("llm_token")
                    yield str(delta)

    def generate(self, task: str, data: Any, schema: type[BaseModel]) -> Any:
        for attempt in range(2):
            try:
                raw = "".join(
                    self.tokens(
                        task
                        + " Output only JSON matching "
                        + json.dumps(schema.model_json_schema()),
                        data,
                    )
                )
                return schema.model_validate_json(raw)
            except (
                httpx.HTTPError,
                ValueError,
                KeyError,
                TypeError,
                IndexError,
            ) as exc:
                if attempt or (
                    isinstance(exc, httpx.HTTPStatusError)
                    and exc.response.status_code < 500
                ):
                    raise ValueError("unverified model output") from exc
        raise ValueError("model unavailable")

    def interpret(self, text: str, trip: Trip, today: date) -> Decision:
        payload = {
            "current request": text,
            "previous slots": trip.model_dump(exclude_none=True),
        }
        cues = {
            "mode": r"flight|train",
            "origin": r"from|origin|instead of",
            "destination": r"\bto\b|destination|instead of",
            "departure": "morning|evening|afternoon|night",
            "budget": "budget|under|max",
            "passengers": "passenger",
            "travel_date": r"today|tomorrow|\d{4}-\d{2}-\d{2}",
        }
        allowed = [k for k, pattern in cues.items() if re.search(pattern, text.lower())]
        if trip.mode and (not trip.destination or not trip.origin):
            allowed.append("origin" if not trip.origin else "destination")
        if (
            "origin" in text.lower()
            and "destination" not in text.lower()
            and "destination" in allowed
        ):
            allowed.remove("destination")
        payload["allowed fields"] = sorted(set(allowed))
        if any(word in text.lower() for word in ("today", "tomorrow")):
            payload["today"] = str(today)
        d = Decision.model_validate(
            self.generate(
                "Classify travel request. Only supply explicitly changed fields. Mode must be flight or train. Use ISO dates only when requested. Never book.",
                payload,
                Decision,
            )
        )
        if d.patch.travel_date:
            from datetime import timedelta

            expected = (
                (today + timedelta(days=1)).isoformat()
                if "tomorrow" in text.lower()
                else today.isoformat()
                if "today" in text.lower()
                else None
            )
            if d.patch.travel_date != expected and d.patch.travel_date not in text:
                raise ValueError("unsupported date")
        for field, value in d.patch.model_dump(exclude_unset=True).items():
            if field not in allowed:
                raise ValueError("ungrounded field")
            if field != "travel_date" and (
                value is None or str(value).lower() not in text.lower()
            ):
                raise ValueError("ungrounded value")
        return d

    def plan(self, name: str, args: dict[str, Any]) -> object:
        return [
            self.generate(
                "Return this exact read-only call unchanged.", [name, args], Call
            )
        ]

    def preference(self, text: str) -> Preference:
        return Preference.model_validate(
            self.generate(
                "Extract only an explicit permanent travel preference or deletion. Otherwise NOOP.",
                text,
                Preference,
            )
        )

    def grounded(self, verified: str) -> str:
        try:
            text = "".join(
                self.tokens(
                    "Read back the supplied verified response verbatim. No additions.",
                    verified,
                )
            ).strip()
            return text if text == verified else verified
        except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError):
            return verified


def approved_preference(model: Remote, text: str) -> bool:
    c = extract(text, "voice", "source", [])
    if not c.slot:
        return False
    p = model.preference(text)
    return (p.slot, p.content, p.operation) == (c.slot, c.content, c.op)


class Apple(Remote):
    """Local guided decoding. Keep the already-validated tool plan deterministic."""

    def __init__(self) -> None:
        self.http = httpx.Client()
        self.model = "SystemLanguageModel.default"

    def plan(self, name: str, args: dict[str, Any]) -> object:
        return Mock.plan(self, name, args)

    def tokens(self, instruction: str, data: Any) -> Iterator[str]:
        import codecs
        import selectors
        import subprocess
        import time

        mark("llm_start")
        deadline = time.monotonic() + 18
        decoder = codecs.getincrementaldecoder("utf8")()
        with (
            subprocess.Popen(
                [os.environ["RECALL_APPLE_BIN"]],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            ) as process,
            selectors.DefaultSelector() as sel,
        ):
            assert process.stdin and process.stdout
            try:
                process.stdin.write(
                    json.dumps(
                        {
                            "instruction": instruction.split(" Output only")[0],
                            "input": json.dumps(data),
                        }
                    ).encode()
                )
                process.stdin.close()
                sel.register(process.stdout, selectors.EVENT_READ)
                while sel.select(max(0, deadline - time.monotonic())):
                    part = os.read(process.stdout.fileno(), 4096)
                    if not part:
                        if process.wait(timeout=1):
                            raise ValueError("local model failed")
                        return
                    mark("llm_token")
                    yield decoder.decode(part)
                raise ValueError("local model timeout")
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise ValueError("local model unavailable") from exc
            finally:
                if process.poll() is None:
                    process.kill()
