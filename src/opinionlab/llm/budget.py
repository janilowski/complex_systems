"""Durable per-model spending limits for OpenAI text requests."""

import sqlite3
from contextlib import closing
from decimal import Decimal
from enum import Enum
from pathlib import Path

# Integer nanodollars per token avoid rounding across requests.
# https://developers.openai.com/api/docs/models/{gpt-6-luna,gpt-6.2-sol}
# Model: (maximum input tokens, ordinary input, cached read, 30-minute write, output).
PRICES = {
    "gpt-6-luna": (922_000, 100, 10, 125, 500),
    "gpt-6.2-sol": (922_000, 2000, 100, 2500, 10_000),
}
NANODOLLARS = 1_000_000_000
LONG_CONTEXT = 272_000
MAX_OUTPUT_TOKENS = 128_000
MAX_LEDGER_NANODOLLARS = 2**63 - 1


class BudgetExceeded(RuntimeError):
    pass


class CacheMode(Enum):
    AUTOMATIC = "implicit"
    DISABLED = "explicit"


class OpenAIBudget:
    def __init__(self, path, model, usd):
        if model not in PRICES:
            raise ValueError(f"No verified OpenAI budget rates for {model}")
        limit = Decimal(usd)
        if not limit.is_finite() or not 0 < limit <= Decimal(MAX_LEDGER_NANODOLLARS) / NANODOLLARS:
            raise ValueError("Budget must be positive and fit in the USD ledger")
        self.path = Path(path)
        self.model = model
        self.limit = int(limit * NANODOLLARS)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS budgets (model TEXT PRIMARY KEY, limit_nusd INTEGER NOT NULL)")
            db.execute("""CREATE TABLE IF NOT EXISTS requests (
                id INTEGER PRIMARY KEY, model TEXT NOT NULL, state TEXT NOT NULL, amount_nusd INTEGER NOT NULL)""")
            db.execute("INSERT OR IGNORE INTO budgets VALUES (?, ?)", (model, self.limit))
            saved, = db.execute("SELECT limit_nusd FROM budgets WHERE model = ?", (model,)).fetchone()
            if saved != self.limit:
                raise ValueError(f"Existing {model} ledger limit is ${Decimal(saved) / NANODOLLARS}")

    def reserve(self, output_limit, cache_mode=CacheMode.AUTOMATIC):
        if type(output_limit) is not int or not 0 < output_limit <= MAX_OUTPUT_TOKENS:
            raise RuntimeError("Invalid maximum output token count")
        max_input, ordinary, _, write, output = PRICES[self.model]
        input_rate = ordinary if cache_mode == CacheMode.DISABLED else write
        # Long context doubles input prices and multiplies output prices by 1.5.
        amount = max_input * input_rate * 2 + output_limit * output * 3 // 2
        with closing(sqlite3.connect(self.path)) as db, db:
            # Serialize the balance check and debit across every worker using this ledger.
            db.execute("BEGIN IMMEDIATE")
            total, = db.execute("SELECT COALESCE(SUM(amount_nusd), 0) FROM requests WHERE model = ?",
                                (self.model,)).fetchone()
            if total + amount > self.limit:
                raise BudgetExceeded(f"{self.model} budget limit ${Decimal(self.limit) / NANODOLLARS}: "
                                   f"${Decimal(total) / NANODOLLARS} accounted, "
                                   f"${Decimal(amount) / NANODOLLARS} needed for next call")
            return db.execute("INSERT INTO requests (model, state, amount_nusd) VALUES (?, 'reserved', ?)",
                              (self.model, amount)).lastrowid

    def settle(self, reservation, usage, cache_mode=CacheMode.AUTOMATIC, *, service_tier="default"):
        if usage.get("prompt_tokens") is None or usage.get("completion_tokens") is None:
            return  # Keep the full reservation when the provider cannot confirm usage.
        inputs, outputs = usage["prompt_tokens"], usage["completion_tokens"]
        details = usage.get("prompt_tokens_details") or {}
        cached = details.get("cached_tokens") or 0
        written = details.get("cache_write_tokens")
        if cache_mode == CacheMode.DISABLED:
            if cached or written:
                raise RuntimeError("Unexpected cache usage on an uncached request; retained the reservation")
            written = 0
        if written is None:
            written = inputs - cached  # Unknown noncached input gets the maximum write price.
        max_input, ordinary, read, write, output = PRICES[self.model]
        if (any(type(n) is not int or n < 0 for n in (inputs, outputs, cached, written))
                or cached + written > inputs or inputs > max_input):
            raise RuntimeError("Unexpected OpenAI token usage; retained the request reservation")
        input_cost = (inputs - cached - written) * ordinary + cached * read + written * write
        amount = input_cost + outputs * output
        if inputs > LONG_CONTEXT:
            amount = 2 * input_cost + outputs * output * 3 // 2
        # Flex halves all rates. Round the total up once for sub-nanodollar cache writes.
        if service_tier == "flex":
            amount = (amount + 1) // 2
        self._finish(reservation, "settled", amount)

    def reject(self, reservation):
        self._finish(reservation, "rejected", 0)

    def _finish(self, reservation, state, amount):
        with closing(sqlite3.connect(self.path)) as db, db:
            result = db.execute("""UPDATE requests SET state = ?, amount_nusd = ?
                                   WHERE id = ? AND model = ? AND state = 'reserved' AND amount_nusd >= ?""",
                                (state, amount, reservation, self.model, amount))
            if result.rowcount != 1:
                raise RuntimeError("Invalid OpenAI budget settlement; retained the request reservation")
