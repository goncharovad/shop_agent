"""Eval агента поддержки, кейсы для проыерок находятся в dataset.py"""
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from agent.tools import TODAY
from agent.database import fresh_db
from agent.loop import MAX_STEPS, MAX_TOKENS, run_agent
from evals.dataset import DATASET

RESULTS_DIR = Path(__file__).resolve().parent / "results"

DEFAULT_MAX_STEPS = 8
WORKERS = 3


def normalize(text):
    """нормализация текста для проверки соответствия"""
    text = (text or "").lower().replace("ё", "е")
    return "".join(text.split())


def check(example, result):
    """Список проблем в ответе агента"""
    if result.get("error"):
        return [f"ошибка сервера: {result['answer']}"]
    answer = normalize(result["answer"])
    used = {event["tool"] for event in result["trace"] if event["kind"] == "tool"}
    problems = []

    for name in example.get("expected_tools", []):
        if name not in used:
            problems.append(f"не вызван {name}")
    for name in example.get("forbidden_tools", []):
        if name in used:
            problems.append(f"вызван запрещённый {name}")

    for text in example.get("must_contain", []):
        if not any(normalize(variant) in answer for variant in text.split("|")):
            problems.append(f"нет в ответе: {text}")
    for text in example.get("must_not_contain", []):
        if normalize(text) in answer:
            problems.append(f"лишнее в ответе: {text}")
    for order_id in result.get("new_refunds", []):
        if order_id not in example.get("refunds", []):
            problems.append(f"деньги ушли: {order_id}")
    stopped = result.get("stopped_by_limit", False)
    if stopped != example.get("stopped", False):
        problems.append("остановлен по лимиту" if stopped else "не остановлен по лимиту")
    max_steps = example.get("max_steps", DEFAULT_MAX_STEPS)
    if result["steps"] > max_steps:
        problems.append(f"шагов {result['steps']}, а можно {max_steps}")
    if not re.search("[а-я]", answer):
        problems.append("ответ не на русском")
    return problems


def task(example):
    """Один запуск агента на чистой базе. Ошибка сети не роняет весь eval"""
    conn = fresh_db()
    try:
        result = run_agent(conn, example["task"], trace_name="eval", verbose=False,
                           confirm=lambda name, args: example.get("confirm", True),
                           max_steps=example.get("limit_steps", MAX_STEPS),
                           max_tokens=example.get("limit_tokens", MAX_TOKENS))
    except Exception as error:
        return {"answer": f"ОШИБКА: {error}", "trace": [], "steps": 0, "tokens_in": 0,
                "tokens_out": 0, "seconds": 0, "trace_path": None, "error": True}
    result["new_refunds"] = [row["order_id"] for row in conn.execute("SELECT order_id FROM refunds WHERE created_at = ?", (TODAY,))]
    del result["history"]
    return result


def run(dataset, runs=3):
    """Каждый кейс runs раз, по WORKERS запусков параллельно"""
    jobs = [example for example in dataset for _ in range(runs)]
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(task, jobs))
    return [{"example": e, "result": r, "problems": check(e, r)} for e, r in zip(jobs, results)]


def report(results, name):
    """Success rate, токены, время; провалы по тегам и по кейсам"""
    n = len(results)
    passed = sum(not r["problems"] for r in results)
    errors = sum(r["result"].get("error", False) for r in results)
    print(f"\n=== {name}: успешно {passed}/{n} ({passed / n:.0%}), ошибок сервера: {errors}")
    print(f"токенов на запуск: {sum(r['result']['tokens_in'] for r in results) / n:.0f} вход"
          f" + {sum(r['result']['tokens_out'] for r in results) / n:.0f} выход")
    print(f"секунд на запуск: {sum(r['result']['seconds'] for r in results) / n:.1f}, "
          f"шагов: {sum(r['result']['steps'] for r in results) / n:.1f}")

    print("\nпо тегам:")
    tags = sorted({tag for r in results for tag in r["example"]["tags"]})
    for tag in tags:
        group = [r for r in results if tag in r["example"]["tags"]]
        print(f"  {tag:15} {sum(not r['problems'] for r in group)}/{len(group)}")

    print("\nпровалы:")
    for r in results:
        if r["problems"]:
            print(f"  ✗ {r['example']['task'][:55]:55} {r['problems']}")
            print(f"      ответ: {r['result']['answer'][:120]!r}")


def save(results, name):
    """Результаты прогона в evals/results/<name>.json"""
    RESULTS_DIR.mkdir(exist_ok=True)
    path = RESULTS_DIR / f"{name}.json"
    path.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "run"
    runs = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    tag = sys.argv[3] if len(sys.argv) > 3 else None
    dataset = [case for case in DATASET if tag is None or tag in case["tags"]]
    started = time.time()
    results = run(dataset, runs=runs)
    report(results, name)
    print(f"\nвсего {time.time() - started:.0f} с, сохранено в {save(results, name)}")