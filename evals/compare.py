"""Сравнение двух прогонов eval до и после изменений в коде"""
import json
import sys

from evals.dataset import DATASET
from evals.run_eval import RESULTS_DIR, check

CASES = {case["task"]: case for case in DATASET}


def load(name):
    """Результаты прогона из evals/results/<name>.json, пересчитанные текущими проверками"""
    results = json.loads((RESULTS_DIR / f"{name}.json").read_text(encoding="utf-8"))
    return [{**r, "problems": check(CASES[r["example"]["task"]], r["result"])}
            for r in results if r["example"]["task"] in CASES]


def summary(results):
    """Основные показатели прогонов"""
    n = len(results)
    return {
        "успешно": f"{sum(not r['problems'] for r in results)}/{n}",
        "ошибок сервера": sum(r["result"].get("error", False) for r in results),
        "токенов": round(sum(r["result"]["tokens_in"] + r["result"]["tokens_out"] for r in results) / n),
        "секунд": round(sum(r["result"]["seconds"] for r in results) / n, 1),
        "шагов": round(sum(r["result"]["steps"] for r in results) / n, 1),
    }

def by_case(results):
    """Количество успешных прогонов по каждому кейсу"""
    cases = {}
    for r in results:
        cases.setdefault(r["example"]["task"], []).append(not r["problems"])
    return {task: (sum(oks), len(oks)) for task, oks in cases.items()}


if __name__ == "__main__":
    before_name, after_name = sys.argv[1], sys.argv[2]
    before, after = load(before_name), load(after_name)

    print(f"{'':15} {before_name:>12} {after_name:>12}")
    before_summary, after_summary = summary(before), summary(after)
    for key in before_summary:
        print(f"{key:15} {before_summary[key]!s:>12} {after_summary[key]!s:>12}")

    print("\nгде изменилось:")
    old, new = by_case(before), by_case(after)
    for task in new:
        if old.get(task) != new[task]:
            was = "{}/{}".format(*old[task]) if task in old else "—"
            print(f"  {was:>4} → {new[task][0]}/{new[task][1]}  {task[:70]}")