# blueticks — Python client for the Blueticks API

Official Python SDK for [Blueticks](https://blueticks.co).

## Install

```bash
pip install blueticks
```

## Quickstart

```python
from blueticks import Blueticks

client = Blueticks(api_key="BLUETICKS_API_KEY")
ping = client.ping()
account = client.account.retrieve()
print(account.name)
```

See https://docs.blueticks.co for full documentation.

## Pricing

The API runs on a cloud WhatsApp number that stays connected 24/7, linked to your own WhatsApp. Plans start at $15 a month for 1 number ($39 for 3 numbers, $99 for 10; yearly is 20% off). The 7-day free trial is for new accounts only, needs no card, and covers 1 number and up to 3 chats. Details: https://dev.blueticks.co/pricing

## Migrating from 3.x → 4.0

The backend renamed the queued-send domain on the wire: `POST/GET/PATCH /v1/messages*` → `POST/GET/PATCH /v1/scheduled-messages*`. To match, the SDK has dropped the `client.messages` resource and moved every queued-send method onto `client.scheduled_messages`. The legacy `client.messages.send(...)` is renamed to `client.scheduled_messages.create(...)`.

```python
# Before (3.x)
client.messages.send(to="+1...", type="text", text="hi")
client.messages.retrieve("msg_1")
client.messages.list()
client.messages.update("msg_1", text="edited")

# After (4.0)
client.scheduled_messages.create(to="+1...", type="text", text="hi")
client.scheduled_messages.retrieve("msg_1")
client.scheduled_messages.list()
client.scheduled_messages.update("msg_1", text="edited")
```

The response type was likewise renamed `Message` → `ScheduledMessage` (same fields). Import from `blueticks.types.scheduled_messages` instead of `blueticks.types.messages`.
