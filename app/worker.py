"""Outbox worker: claims events with FOR UPDATE SKIP LOCKED and runs their handler.

Run: `uv run python -m app.worker`. One event at a time keeps replies in order per conversation.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import httpx
from psycopg_pool import AsyncConnectionPool

from app import catalog, llm, whatsapp
from app.config import settings
from app.db import make_pool

log = logging.getLogger("daberha.worker")

MAX_ATTEMPTS = 5
LOCK = "2 minutes"
IDLE_SLEEP_S = 0.5
UNSUPPORTED_REPLY = "معلش، أنا بفهم الرسايل المكتوبة بس دلوقتي. ممكن تكتبيلي طلبك؟"


@dataclass(frozen=True, slots=True)
class Deps:
    pool: AsyncConnectionPool
    graph: httpx.AsyncClient
    ollama: httpx.AsyncClient


async def on_message_received(deps: Deps, p: dict) -> None:
    async with deps.pool.connection() as conn:
        msg = await (
            await conn.execute(
                """
                select m.text, m.created_at, m.conversation_id, c.status, c.customer_id,
                       exists (select 1 from messages n
                               where n.conversation_id = m.conversation_id and n.direction = 'in'
                                 and n.created_at > m.created_at) as superseded
                from messages m join conversations c on c.id = m.conversation_id
                where m.id = %s
                """,
                (p["message_id"],),
            )
        ).fetchone()
    # A newer message's event answers the whole burst with full history; Staff own handed-off chats.
    if msg["superseded"] or msg["status"] != "open":
        return

    try:
        await whatsapp.mark_read_typing(deps.graph, p["phone_number_id"], p["wamid"])
    except httpx.HTTPStatusError as e:  # cosmetic; never block the reply on it
        log.warning("typing indicator failed: %s %s", e.response.status_code, e.response.text)

    asked: list[tuple[int, str | None]] = []  # (product_id, sku) for customer_interactions
    if msg["text"] is None:
        reply = UNSUPPORTED_REPLY
    else:
        async with deps.pool.connection() as conn:
            history = await (
                await conn.execute(
                    """
                    select direction, text from messages
                    where conversation_id = %s and text is not null and created_at <= %s
                    order by created_at desc limit 12
                    """,
                    (msg["conversation_id"], msg["created_at"]),
                )
            ).fetchall()
            found = await catalog.lookup(conn, msg["text"])
        asked = [(i.product_id, i.sku) for i in found.requested]
        pinned = {i.product_id for i in found.requested}
        asked += [(pid, None) for pid in found.asked_products - pinned]
        if found.sold_out:
            reply = found.sold_out_reply()
        else:
            turns = [("user" if h["direction"] == "in" else "assistant", h["text"]) for h in reversed(history)]
            prompt = llm.build_prompt(llm.system_prompt(settings.store_name, found.in_stock), turns)
            reply = await llm.complete(deps.ollama, prompt)

    await whatsapp.send_text(deps.graph, p["phone_number_id"], p["to"], reply)
    log.info("replied to %s: %s", p["to"], reply)

    async with deps.pool.connection() as conn, conn.transaction():
        await conn.execute(
            "insert into messages (conversation_id, direction, text) values (%s, 'out', %s)",
            (msg["conversation_id"], reply),
        )
        for product_id, sku in asked:
            await conn.execute(
                """
                insert into customer_interactions (customer_id, conversation_id, product_id, sku, kind)
                values (%s, %s, %s, %s, 'asked')
                """,
                (msg["customer_id"], msg["conversation_id"], product_id, sku),
            )


HANDLERS: dict[str, Callable[[Deps, dict], Awaitable[None]]] = {
    "message.received": on_message_received,
}


async def claim(pool: AsyncConnectionPool) -> dict | None:
    """Next due event, or one whose lock expired (a crashed worker)."""
    async with pool.connection() as conn:
        return await (
            await conn.execute(
                f"""
                update events
                   set status = 'processing', locked_until = now() + interval '{LOCK}', attempts = attempts + 1
                 where id = (
                   select id from events
                    where (status in ('new', 'retry') and available_at <= now())
                       or (status = 'processing' and locked_until < now())
                    order by id
                    for update skip locked
                    limit 1)
                returning id, type, payload, attempts
                """
            )
        ).fetchone()


async def run_one(deps: Deps, event: dict) -> None:
    try:
        await HANDLERS[event["type"]](deps, event["payload"])
    except Exception as e:  # retry boundary: any handler failure is recorded on the event
        dead = event["attempts"] >= MAX_ATTEMPTS
        log.exception("event %s (%s) failed, attempt %s%s", event["id"], event["type"], event["attempts"], ", dead" if dead else "")
        error = f"{type(e).__name__}: {e}"
        if isinstance(e, httpx.HTTPStatusError):
            error += f" {e.response.text}"
        async with deps.pool.connection() as conn:
            await conn.execute(
                """
                update events set status = %s, last_error = %s, locked_until = null,
                       available_at = now() + make_interval(secs => power(2, attempts))
                 where id = %s
                """,
                ("dead" if dead else "retry", error, event["id"]),
            )
    else:
        async with deps.pool.connection() as conn:
            await conn.execute("update events set status = 'done', locked_until = null where id = %s", (event["id"],))


async def main() -> None:
    if not settings.whatsapp_token:
        raise SystemExit("WHATSAPP_TOKEN is not set: the worker sends replies and needs it")
    async with make_pool() as pool, whatsapp.graph_client() as graph, llm.ollama_client() as ollama:
        deps = Deps(pool, graph, ollama)
        log.info("worker up; model %s", settings.ollama_model)
        while True:
            event = await claim(pool)
            if event is None:
                await asyncio.sleep(IDLE_SLEEP_S)
            else:
                await run_one(deps, event)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    asyncio.run(main())
