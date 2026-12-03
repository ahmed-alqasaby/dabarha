"""Expose the local API through Cloudflare and point Meta's webhook at it.

    uv run python -m app.tunnel                      # quick tunnel (new *.trycloudflare.com URL each run)
    uv run python -m app.tunnel --url https://x.y    # stable URL (named tunnel): only register it

Registration, after the public URL answers Meta's handshake:
  1. POST /{app-id}/subscriptions (app token `id|secret`): object=whatsapp_business_account,
     callback_url, verify_token, fields=messages. The same thing as WhatsApp → Configuration →
     Callback URL in the App Dashboard. Meta calls GET /webhooks/meta to verify before saving.
  2. POST /{waba-id}/subscribed_apps (no body): the WABA delivers its events to this app,
     and any per-WABA override callback is cleared so the app-level URL wins.
"""

import argparse
import asyncio
import re
import secrets
import sys

import httpx

from app.config import settings
from app.main import WEBHOOK_PATH

_QUICK_URL = re.compile(rb"https://[a-z0-9]+(?:-[a-z0-9]+)+\.trycloudflare\.com")


async def _pipe(stream: asyncio.StreamReader) -> None:
    while line := await stream.readline():
        sys.stderr.buffer.write(line)
        sys.stderr.flush()


async def start_quick_tunnel(local: str) -> tuple[asyncio.subprocess.Process, str, asyncio.Task]:
    # http2 over TCP 443: QUIC (UDP 7844) is blocked on many networks, and cloudflared then
    # spends a minute or more retrying it before the tunnel serves anything.
    proc = await asyncio.create_subprocess_exec(
        "cloudflared", "tunnel", "--no-autoupdate", "--protocol", "http2", "--url", local,
        stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE,
    )  # fmt: skip
    async with asyncio.timeout(60):
        while line := await proc.stderr.readline():
            sys.stderr.buffer.write(line)
            if found := _QUICK_URL.search(line):
                # Keep draining cloudflared's log, or it blocks on a full pipe.
                return proc, found.group().decode(), asyncio.create_task(_pipe(proc.stderr))
    raise SystemExit(f"cloudflared exited ({await proc.wait()}) before printing a tunnel URL")


async def wait_until_public(callback: str) -> None:
    """Do Meta's handshake ourselves until it passes: the new hostname takes a few seconds to resolve."""
    challenge = secrets.token_hex(8)
    params = {"hub.mode": "subscribe", "hub.verify_token": settings.meta_verify_token, "hub.challenge": challenge}
    async with httpx.AsyncClient(timeout=10) as client:
        for _ in range(60):
            try:
                r = await client.get(callback, params=params)
                if r.status_code == 200 and r.text == challenge:
                    return
                print(f"waiting for {callback}: HTTP {r.status_code}", file=sys.stderr)
            except httpx.HTTPError as e:
                print(f"waiting for {callback}: {type(e).__name__}", file=sys.stderr)
            await asyncio.sleep(3)
    raise SystemExit(f"{callback} never answered the verification handshake")


def _require_success(step: str, r: httpx.Response) -> None:
    if r.is_error or r.json().get("success") is not True:
        raise SystemExit(f"Meta rejected {step}: HTTP {r.status_code} {r.text}")


async def register_with_meta(callback: str) -> None:
    async with httpx.AsyncClient(base_url=settings.graph_url, timeout=30) as graph:
        for attempt in range(1, 7):
            r = await graph.post(
                f"/{settings.meta_app_id}/subscriptions",
                params={"access_token": f"{settings.meta_app_id}|{settings.meta_app_secret}"},
                data={
                    "object": "whatsapp_business_account",
                    "callback_url": callback,
                    "verify_token": settings.meta_verify_token,
                    "fields": "messages",
                },
            )
            # 2200 = Meta's own GET to the callback failed. A fresh quick tunnel answers 502/530 from
            # some Cloudflare edges for a while after it already works from ours, so try again.
            if r.is_error and r.json().get("error", {}).get("code") == 2200 and attempt < 6:
                print(f"Meta could not reach the callback yet ({r.json()['error']['message']}); retrying", file=sys.stderr)
                await asyncio.sleep(10)
                continue
            break
        _require_success("app webhook subscription", r)
        if not settings.whatsapp_waba_id:
            print("WHATSAPP_WABA_ID not set: skipped subscribing the WABA to the app", file=sys.stderr)
            return
        r = await graph.post(
            f"/{settings.whatsapp_waba_id}/subscribed_apps",
            headers={"Authorization": f"Bearer {settings.whatsapp_token}"},
        )
        _require_success("WABA subscribed_apps", r)


async def main(url: str | None) -> None:
    local = f"http://127.0.0.1:{settings.app_port}"
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            (await client.get(f"{local}/healthz")).raise_for_status()
    except httpx.HTTPError as e:
        raise SystemExit(f"API not healthy at {local} ({e}); start it first: uv run python -m app") from e

    if url is not None:
        callback = url.rstrip("/") + WEBHOOK_PATH
        await wait_until_public(callback)
        await register_with_meta(callback)
        print(f"\nMeta now delivers WhatsApp webhooks to {callback}")
        return

    proc, public, drain = await start_quick_tunnel(local)
    try:
        callback = public + WEBHOOK_PATH
        await wait_until_public(callback)
        await register_with_meta(callback)
        print(f"\nMeta now delivers WhatsApp webhooks to {callback}\nCtrl-C stops the tunnel.\n", flush=True)
        await proc.wait()
        await drain
        raise SystemExit(f"cloudflared exited with {proc.returncode}")
    finally:
        if proc.returncode is None:
            proc.terminate()
            await proc.wait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", help="stable public base URL (named tunnel); skips starting a quick tunnel")
    asyncio.run(main(parser.parse_args().url))
