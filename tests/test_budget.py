import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from opinionlab.llm.budget import BudgetExceeded, CacheMode, OpenAIBudget


class BudgetTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "budget.sqlite"

    def test_persistent_concurrent_reservations_cannot_exceed_model_limit(self):
        def reserve(_):
            budget = OpenAIBudget(self.path, "gpt-6.2-sol", "5")
            try:
                return budget.reserve(1024)
            except RuntimeError:
                return None

        with ThreadPoolExecutor(4) as pool:
            reservations = [r for r in pool.map(reserve, range(4)) if r is not None]
        self.assertEqual(len(reservations), 1)
        with self.assertRaisesRegex(ValueError, "Existing"):
            OpenAIBudget(self.path, "gpt-6.2-sol", "10")
        OpenAIBudget(self.path, "gpt-6-luna", "1").reserve(1024)
        restarted = OpenAIBudget(self.path, "gpt-6.2-sol", "5")
        restarted.settle(reservations[0], {})
        with self.assertRaisesRegex(RuntimeError, "budget limit"):
            restarted.reserve(1024)

    def test_uncached_reservation_survives_unknown_usage(self):
        budget = OpenAIBudget(self.path, "gpt-6.2-sol", "3.70336")
        with self.assertRaises(BudgetExceeded):
            budget.reserve(1024)
        reservation = budget.reserve(1024, CacheMode.DISABLED)
        budget.settle(reservation, {}, CacheMode.DISABLED)
        with self.assertRaises(BudgetExceeded):
            budget.reserve(1024, CacheMode.DISABLED)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT state, amount_nusd FROM requests").fetchone(),
                             ("reserved", 3_703_360_000))

    def test_known_usage_and_unknown_cache_writes(self):
        budget = OpenAIBudget(self.path, "gpt-6.2-sol", "10")
        cases = [
            (1000, {"cached_tokens": 400, "cache_write_tokens": 500}, 100*2000 + 400*100 + 500*2500 + 10_000),
            (1000, {"cached_tokens": 400}, 400*100 + 600*2500 + 10_000),
            (300_000, {"cached_tokens": 99, "cache_write_tokens": 0}, 2*(299_901*2000 + 99*100) + 15_000),
        ]
        for count, details, expected in cases:
            with self.subTest(count=count, details=details):
                request = budget.reserve(1024)
                budget.settle(request, {"prompt_tokens": count, "completion_tokens": 1,
                                        "prompt_tokens_details": details})
                with closing(sqlite3.connect(self.path)) as db:
                    row = db.execute("SELECT state, amount_nusd FROM requests WHERE id = ?", (request,)).fetchone()
                self.assertEqual(row, ("settled", expected))
