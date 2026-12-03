"""Webhook receiver. It only records: the reply is the worker's job, so Meta gets its 200 fast."""

import hmac
import json
import logging
from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from psycopg.types.json import Jsonb

from app.config import settings
from app.db import make_pool
from app.whatsapp import Inbound, inbound_messages, signature_ok

log = logging.getLogger("daberha.webhook")
WEBHOOK_PATH = "/webhooks/meta"


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with make_pool() as pool:
        app.state.pool = pool
        yield


app = FastAPI(title="Daberha demo", lifespan=lifespan)


@app.get("/healthz")
async def healthz(request: Request) -> dict:
    async with request.app.state.pool.connection() as conn:
        await conn.execute("select 1")
    return {"ok": True}


@app.get(WEBHOOK_PATH, response_class=PlainTextResponse)
async def verify(
    mode: str = Query(alias="hub.mode"),
    token: str = Query(alias="hub.verify_token"),
    challenge: str = Query(alias="hub.challenge"),
) -> str:
    """Meta's subscription handshake: echo `hub.challenge` if the verify token matches."""
    if mode != "subscribe" or not hmac.compare_digest(token, settings.meta_verify_token):
        raise HTTPException(403, "verify token mismatch")
    return challenge


@app.post(WEBHOOK_PATH)
async def receive(request: Request) -> dict:
    body = await request.body()
    if not signature_ok(body, request.headers.get("x-hub-signature-256")):
        raise HTTPException(401, "bad signature")
    payload = json.loads(body)
    if payload.get("object") == "whatsapp_business_account":
        async with request.app.state.pool.connection() as conn:
            for message in inbound_messages(payload):
                await _record(conn, message)
    return {"ok": True}


async def _record(conn: psycopg.AsyncConnection, m: Inbound) -> None:
    """Customer, open conversation, message and `message.received` event in one transaction.

    A redelivered webhook (same wamid) hits the events dedupe key and rolls the whole thing back.
    """
    async with conn.transaction():
        customer = await (
            await conn.execute(
                """
                insert into customers (phone, name, source) values (%s, %s, 'whatsapp')
                on conflict (phone) do update set name = coalesce(customers.name, excluded.name)
                returning id
                """,
                (f"+{m.wa_id}", m.name),
            )
        ).fetchone()
        conversation = await (
            await conn.execute(
                """
                insert into conversations (customer_id, channel) values (%s, 'whatsapp')
                on conflict (customer_id, channel) where status = 'open'
                do update set status = conversations.status -- no-op, so RETURNING yields the open row
                returning id
                """,
                (customer["id"],),
            )
        ).fetchone()
        message = await (
            await conn.execute(
                "insert into messages (conversation_id, direction, text) values (%s, 'in', %s) returning id",
                (conversation["id"], m.text),
            )
        ).fetchone()
        event = await (
            await conn.execute(
                """
                insert into events (type, payload, dedupe_key) values ('message.received', %s, %s)
                on conflict (dedupe_key) do nothing
                returning id
                """,
                (
                    Jsonb(
                        {
                            "message_id": str(message["id"]),
                            "wamid": m.wamid,
                            "to": m.wa_id,
                            "phone_number_id": m.phone_number_id,
                        }
                    ),
                    f"wa:{m.wamid}",
                ),
            )
        ).fetchone()
        if event is None:
            log.info("duplicate delivery of %s ignored", m.wamid)
            raise psycopg.Rollback()
