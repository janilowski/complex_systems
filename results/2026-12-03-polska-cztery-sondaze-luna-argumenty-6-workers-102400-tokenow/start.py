"""Run four survey simulations on their shared Luna ledger."""
import os
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
import httpx
from opinionlab.llm import __main__ as cli
from opinionlab.llm.budget import BudgetExceeded, CacheMode, OpenAIBudget
from opinionlab.llm.schemas import OpenAIRuntime

work = Path(__file__).resolve().parent
ledger = Path('runs/openai-1000/luna/budget.sqlite')
model = 'gpt-6-luna'
condition = threading.Condition()
active = set()


class SharedBudget(OpenAIBudget):
    def reserve(self, output_limit, cache_mode=CacheMode.AUTOMATIC):
        # Wait for other in-flight requests to settle before reporting a budget stop.
        with condition:
            while True:
                with closing(sqlite3.connect(self.path)) as db:
                    self.limit, = db.execute('SELECT limit_nusd FROM budgets WHERE model=?', (self.model,)).fetchone()
                try:
                    reservation = super().reserve(output_limit, cache_mode)
                except BudgetExceeded:
                    if cache_mode == CacheMode.AUTOMATIC or not active:
                        raise
                    condition.wait()
                else:
                    active.add(threading.get_ident())
                    return reservation


class SharedChat(cli.OpenAIChat):
    def _complete(self, request):
        try:
            return super()._complete(request)
        finally:
            with condition:
                active.discard(threading.get_ident())
                condition.notify_all()


def run(topic):
    args = SimpleNamespace(scenario=Path('runs/poland/scenarios') / (topic + '.json'),
        prompts=Path('prompts/arguments'), runs=work/topic, repetition=0,
        blind_start=True, unique_sentences=True, stop_after_unchanged=100,
        workers=6, max_output_tokens=102400, reasoning_effort='medium', service_tier='default',
        budget_ledger=ledger, budget_usd='10')
    with httpx.Client(base_url='https://api.openai.com', headers={'Authorization': 'Bearer ' + os.environ['OPENAI_API_KEY']},
                      timeout=httpx.Timeout(180, connect=5), trust_env=False) as client:
        try:
            cli.run(args, client, OpenAIRuntime(model_id=model))
        except Exception as exc:
            print(topic, type(exc).__name__, str(exc), flush=True)


if __name__ == '__main__':
    cli.OpenAIBudget = SharedBudget
    cli.OpenAIChat = SharedChat
    topics = ('coal', 'eu-integration', 'conscription', 'cpk')
    if any((work/t).exists() for t in topics):
        raise SystemExit('Existing run directories')
    with ThreadPoolExecutor(max_workers=len(topics)) as pool:
        list(pool.map(run, topics))
