"""One key per create call: a lost answer must not send a customer's message twice."""

from __future__ import annotations

from typing import Any, Callable

import httpx
import pytest

from blueticks import Blueticks
from blueticks._errors import APIError

CHAT = "15550100001@c.us"
MESSAGE = {
    "id": "msg_1",
    "to": CHAT,
    "type": "text",
    "status": "pending",
    "createdAt": "2026-04-22T10:00:00Z",
}
CAMPAIGN = {
    "cmpId": "cmp_1",
    "name": "n",
    "audienceId": "aud_1",
    "status": "pending",
    "totalCount": 1,
    "sentCount": 0,
    "deliveredCount": 0,
    "readCount": 0,
    "failedCount": 0,
    "createdAt": "2026-04-22T10:00:00Z",
}


class FakeServer:
    """Acts once per key (every time without one) and loses the first ``lost`` answers."""

    def __init__(self, lost: int = 0) -> None:
        self.lost = lost
        self.created = 0
        self.keys: list[str | None] = []
        self.client = Blueticks(
            api_key="bt_test_x",
            base_url="https://example.test",
            max_retries=2,
            _http_transport=httpx.MockTransport(self._handle),
        )

    def _handle(self, request: httpx.Request) -> httpx.Response:
        key = request.headers.get("idempotency-key")
        if key is None or key not in self.keys:
            self.created += 1
        self.keys.append(key)
        if len(self.keys) <= self.lost:
            raise httpx.ReadTimeout("answer lost")
        data = CAMPAIGN if request.url.path == "/v1/campaigns" else MESSAGE
        return httpx.Response(200, json={"success": True, "data": data})


TEXT: dict[str, Any] = {"type": "text", "text": "hi"}
MEDIA: dict[str, Any] = {"type": "media", "media_url": "https://example.test/a.png"}
POLL: dict[str, Any] = {"type": "poll", "poll_question": "q", "poll_options": ["a", "b"]}
AT = "2030-01-01T00:00:00Z"
Create = Callable[[Blueticks], Any]
CREATES: dict[str, Create] = {
    "text send": lambda c: c.messages.send(CHAT, **TEXT),
    "media send": lambda c: c.messages.send(CHAT, **MEDIA),
    "poll send": lambda c: c.messages.send(CHAT, **POLL),
    "scheduled text": lambda c: c.scheduled_messages.create(CHAT, send_at=AT, **TEXT),
    "scheduled media": lambda c: c.scheduled_messages.create(CHAT, send_at=AT, **MEDIA),
    "scheduled poll": lambda c: c.scheduled_messages.create(CHAT, send_at=AT, **POLL),
    "campaign": lambda c: c.campaigns.create(name="n", audience_id="aud_1", text="hi"),
}
every_create = pytest.mark.parametrize("create", CREATES.values(), ids=CREATES.keys())


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("blueticks._transport.time.sleep", lambda _s: None)


@every_create
@pytest.mark.parametrize("lost", [1, 2])
def test_lost_answer_creates_one(create: Create, lost: int) -> None:
    server = FakeServer(lost)
    create(server.client)
    assert len(server.keys) == lost + 1
    assert len(set(server.keys)) == 1
    key = server.keys[0]
    assert key is not None and key.startswith("bt-auto-") and len(key) <= 64
    assert server.created == 1


@every_create
def test_two_separate_calls_create_two(create: Create) -> None:
    server = FakeServer()
    create(server.client)
    create(server.client)
    assert server.created == 2


def test_the_callers_key_wins_on_every_attempt() -> None:
    server = FakeServer(lost=2)
    server.client.scheduled_messages.create(CHAT, idempotency_key="order-1", **TEXT)
    assert server.keys == ["order-1"] * 3


def test_an_automatic_key_does_not_turn_on_5xx_retries() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(503, json={"error": {"code": "internal_error", "message": "x"}})

    client = Blueticks(api_key="bt_test_x", _http_transport=httpx.MockTransport(handler))
    with pytest.raises(APIError):
        client.messages.send(CHAT, **TEXT)
    assert len(calls) == 1


def test_reads_carry_no_key() -> None:
    server = FakeServer()
    server.client._request("GET", "/v1/scheduled-messages/msg_1")
    assert server.keys == [None]
