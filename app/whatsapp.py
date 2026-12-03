"""WhatsApp Cloud API: webhook signature, inbound parsing, sending."""

import hashlib
import hmac
from collections.abc import Iterator
from dataclasses import dataclass

import httpx

from app.config import settings


@dataclass(frozen=True, slots=True)
class Inbound:
    wamid: str
    wa_id: str  # sender, digits only, e.g. 201001234567
    name: str | None
    phone_number_id: str  # our business number that received it
    text: str | None  # None for media without a caption, stickers, locations, ...


def signature_ok(body: bytes, header: str | None) -> bool:
    """Check `X-Hub-Signature-256: sha256=<hex HMAC of the raw body with the app secret>`."""
    if header is None or not header.startswith("sha256="):
        return False
    expected = hmac.new(settings.meta_app_secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(header.removeprefix("sha256="), expected)


def _text_of(message: dict) -> str | None:
    match message["type"]:
        case "text":
            return message["text"]["body"]
        case "button":
            return message["button"]["text"]
        case "interactive":
            reply = message["interactive"]
            return reply[reply["type"]]["title"]  # button_reply / list_reply
        case "image" | "video" | "document":
            return message[message["type"]].get("caption")
        case _:
            return None


def inbound_messages(payload: dict) -> Iterator[Inbound]:
    """Shopper messages in a `whatsapp_business_account` webhook; status updates are skipped."""
    for entry in payload.get("entry", ()):
        for change in entry.get("changes", ()):
            if change.get("field") != "messages":
                continue
            value = change["value"]
            names = {c["wa_id"]: c.get("profile", {}).get("name") for c in value.get("contacts", ())}
            phone_number_id = value["metadata"]["phone_number_id"]
            for message in value.get("messages", ()):
                yield Inbound(
                    wamid=message["id"],
                    wa_id=message["from"],
                    name=names.get(message["from"]),
                    phone_number_id=phone_number_id,
                    text=_text_of(message),
                )


def graph_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        base_url=settings.graph_url,
        headers={"Authorization": f"Bearer {settings.whatsapp_token}"},
        timeout=20,
    )


async def send_text(graph: httpx.AsyncClient, phone_number_id: str, to: str, body: str) -> str:
    """Send a text reply; returns the outbound wamid."""
    r = await graph.post(
        f"/{phone_number_id}/messages",
        json={"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": body}},
    )
    r.raise_for_status()
    return r.json()["messages"][0]["id"]


async def mark_read_typing(graph: httpx.AsyncClient, phone_number_id: str, wamid: str) -> None:
    """Blue ticks plus the "typing…" bubble while the model writes (cleared by our reply or after 25 s)."""
    r = await graph.post(
        f"/{phone_number_id}/messages",
        json={
            "messaging_product": "whatsapp",
            "status": "read",
            "message_id": wamid,
            "typing_indicator": {"type": "text"},
        },
    )
    r.raise_for_status()
