"""Local Claude spend tracker: adds up response.usage across runs and stops at a dollar cap.

Spend is kept in .claude_spend.json at the repo root (gitignored). Cap defaults to $90;
override with CLAUDE_BUDGET_USD in .env. Delete the file to reset the count.
This only sees calls made through this module, so the Console limit stays the hard stop.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path

LEDGER = Path(__file__).resolve().parent.parent / ".claude_spend.json"
_lock = threading.RLock()  # the eval runs cases in parallel threads

# USD per 1M tokens: (input, output, cache read). Cache writes (5 min TTL) bill at 1.25x input.
PRICES = {
    "claude-opus-5-5": (4.00, 20.00, 0.20),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
}
FALLBACK = PRICES["claude-opus-5-5"]  # unknown model: assume the pricier rate


class BudgetExceeded(RuntimeError):
    pass


def limit() -> float:
    return float(os.getenv("CLAUDE_BUDGET_USD", "90"))


def spent() -> float:
    with _lock:
        if not LEDGER.exists():
            return 0.0
        return float(json.loads(LEDGER.read_text()).get("spent_usd", 0.0))


def check() -> None:
    """Call before each request. Raises once the cap is reached."""
    if spent() >= limit():
        raise BudgetExceeded(
            f"Claude budget reached: ${spent():.2f} of ${limit():.2f}. "
            "Raise CLAUDE_BUDGET_USD or delete .claude_spend.json to reset."
        )


def cost(model: str, usage) -> float:
    inp, out, cache_read = PRICES.get(model, FALLBACK)
    tokens = (
        usage.input_tokens * inp
        + (usage.cache_creation_input_tokens or 0) * inp * 1.25
        + (usage.cache_read_input_tokens or 0) * cache_read
        + usage.output_tokens * out
    )
    return tokens / 1_000_000


def record(model: str, usage) -> float:
    """Call after each response. Returns this call's cost in USD."""
    amount = cost(model, usage)
    with _lock:
        # write, then swap in: a second process never reads a half-written file. One temp file per process, so
        # two processes never move each other's file away.
        tmp = LEDGER.with_name(f"{LEDGER.stem}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps({"spent_usd": round(spent() + amount, 6)}))
        os.replace(tmp, LEDGER)
    return amount
