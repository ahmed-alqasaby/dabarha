"""Jais-3 through Ollama.

The Ollama modelfile for this GGUF has `TEMPLATE {{ .Prompt }}`, so /api/chat would drop the
system message. We render the GGUF's own chat template here and call /api/generate with raw=true.
The generation prompt pre-fills an empty think block: the 0.9B model answers directly, in ~1-4 s.
"""

import re

import httpx

from app.catalog import Item
from app.config import settings

_START, _END = "<|ifm|im_start|>", "<|ifm|im_end|>"
_THINK = re.compile(r"^.*</ifm\|think\w*>", re.S)


def _plain(text: str) -> str:
    """Stop Shopper text from forging control tokens."""
    return text.replace("<|", "<").replace("<ifm|", "<ifm ").replace("</ifm|", "</ifm ")


def system_prompt(store: str, items: list[Item]) -> str:
    catalog = "\n".join(i.line() for i in items)
    return (
        f"أنت مساعد مبيعات على واتساب لمتجر ملابس مصري اسمه {store}. "
        "رد باللهجة المصرية بجملة أو جملتين بس. "
        "استخدم المنتجات والأسعار اللي في القايمة تحت بس، ومتألفش منتج أو سعر. "
        "أي حاجة مش في القايمة مش متاحة. "
        "الدفع كاش عند الاستلام.\n"
        f"المتاح دلوقتي:\n{catalog}"
    )


def build_prompt(system: str, turns: list[tuple[str, str]]) -> str:
    """`turns` are (role, text) with role 'user' or 'assistant', oldest first."""
    parts = ["<|begin_of_text|>", f"{_START}system\n{_plain(system)}{_END}"]
    for role, text in turns:
        if role == "user":
            parts.append(f"{_START}user\n{_plain(text)}{_END}")
        else:
            parts.append(f"{_START}assistant<ifm|think>\n</ifm|think>{_plain(text)}{_END}")
    parts.append(f"{_START}assistant\n<ifm|think_faster>\n</ifm|think_faster>")
    return "".join(parts)


def ollama_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url=settings.ollama_url, timeout=120)


async def complete(ollama: httpx.AsyncClient, prompt: str) -> str:
    r = await ollama.post(
        "/api/generate",
        json={
            "model": settings.ollama_model,
            "prompt": prompt,
            "raw": True,
            "stream": False,
            "keep_alive": "30m",
            "options": {"temperature": 0.3, "num_predict": 300, "num_ctx": 4096, "stop": [_END]},
        },
    )
    r.raise_for_status()
    reply = _THINK.sub("", r.json()["response"]).strip()
    if not reply:
        raise ValueError("model returned an empty reply")
    return reply
