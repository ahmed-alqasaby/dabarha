"""Catalog lookup for a Shopper message.

Keyword overlap over the whole (small, demo) catalog. The real path is pgvector search on
product_embeddings; this keeps the demo free of an embedding model.

Stock is decided here, in code: the 0.9B model answers "yes, available" to almost any
availability question, so it only ever sees in-stock variants, and a request for a sold-out
variant is answered by `sold_out_reply` without the model.
"""

import re
from dataclasses import dataclass
from decimal import Decimal

import psycopg

_NORMALIZE = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي"})
# How Egyptian Shoppers write sizes.
_SIZE_WORDS = {"S": "سمول", "M": "ميديم ام", "L": "لارج", "XL": "اكس لارج"}
_WORD = re.compile(r"\w+")
_ARTICLES = ("وال", "بال", "فال", "كال", "ال")  # و/ب/ف/ك + the definite article


def _tokens(text: str) -> set[str]:
    out = set()
    for w in _WORD.findall(text.lower().translate(_NORMALIZE)):
        for article in _ARTICLES:
            if w.startswith(article) and len(w) - len(article) >= 3:
                w = w[len(article) :]
                break
        out.add(w)
    return out


def _overlap(query: set[str], words: set[str]) -> int:
    """Catalog words the query hits; a 3+ letter query word may be a prefix (طرح ~ طرحه)."""
    return sum(any(q == w or (len(q) >= 3 and w.startswith(q)) for q in query) for w in words)


def _egp(amount: Decimal) -> str:
    return f"{amount.normalize():f} جنيه"


@dataclass(frozen=True, slots=True)
class Item:
    product_id: int
    sku: str
    name_ar: str
    size: str
    color: str
    pack_size: int
    price_egp: Decimal
    stock_qty: int

    def line(self) -> str:
        pack = f" | علبة {self.pack_size} قطع" if self.pack_size > 1 else ""
        return f"- {self.name_ar} | مقاس {self.size} | لون {self.color}{pack} | {_egp(self.price_egp)}"


@dataclass(frozen=True, slots=True)
class Lookup:
    in_stock: list[Item]  # most relevant first; the only items the model sees
    requested: list[Item]  # variants the message pins down by product + color/size
    alternatives: list[Item]  # in-stock variants of the requested product
    asked_products: set[int]  # products the message names

    @property
    def sold_out(self) -> bool:
        return bool(self.requested) and all(i.stock_qty == 0 for i in self.requested)

    def sold_out_reply(self) -> str:
        r = self.requested[0]
        reply = f"للأسف {r.name_ar} لون {r.color} مقاس {r.size} مش متاح دلوقتي."
        if not self.alternatives:
            return reply + " تحب/ي أرشحلك حاجة تانية؟"
        options = "، ".join(f"مقاس {a.size} لون {a.color} بـ {_egp(a.price_egp)}" for a in self.alternatives)
        return f"{reply} المتاح من نفس الموديل: {options}."


async def lookup(conn: psycopg.AsyncConnection, text: str, limit: int = 8) -> Lookup:
    rows = await (
        await conn.execute(
            """
            select p.id product_id, v.sku, p.name_ar, p.name_en, p.category, v.size, v.color,
                   v.pack_size, v.price_egp, v.stock_qty
            from variants v join products p on p.id = v.product_id
            where p.active
            order by p.id, v.sku
            """
        )
    ).fetchall()
    query = _tokens(text)
    scored: list[tuple[bool, int, int, Item]] = []
    rank_in_product: dict[int, int] = {}
    for r in rows:
        named = _overlap(query, _tokens(f"{r['name_ar']} {r['name_en']} {r['category']}")) > 0
        attrs = _overlap(query, _tokens(f"{r['color']} {r['size']} {_SIZE_WORDS.get(r['size'], '')}"))
        rank = rank_in_product[r["product_id"]] = rank_in_product.get(r["product_id"], -1) + 1
        item = Item(
            r["product_id"], r["sku"], r["name_ar"], r["size"], r["color"], r["pack_size"], r["price_egp"], r["stock_qty"]
        )
        scored.append((named, attrs, rank, item))

    asked = {i.product_id for named, _, _, i in scored if named}
    best = max((attrs for named, attrs, _, _ in scored if named), default=0)
    requested = [i for named, attrs, _, i in scored if named and best > 0 and attrs == best]
    requested_ids = {i.product_id for i in requested}
    alternatives = [i for *_, i in scored if i.product_id in requested_ids and i.stock_qty > 0]

    # Named products first, then attribute hits; among ties one variant per product at a time.
    ranked = sorted(scored, key=lambda s: (not s[0], -s[1], s[2]))
    in_stock = [i for *_, i in ranked if i.stock_qty > 0][:limit]
    return Lookup(in_stock, requested, alternatives, asked)
