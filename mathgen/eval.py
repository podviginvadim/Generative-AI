"""Эвал-пайплайн. Три метрики, которые защищают проект.

  METRIC 1 — Validity rate (главная):
      доля сгенерированных задач, прошедших независимый валидатор.
      Показывает, как часто LLM врёт в собственном эталоне и насколько
      наш слой валидации это ловит.

  METRIC 2 — Checker accuracy:
      точность детерминированной проверки ответа на размеченном наборе
      кейсов (эквивалентные формы, мусорный ввод, близкие-но-неверные).
      Это доказывает, что вердикт «верно/неверно» надёжен.

  METRIC 3 — Scenario pass-rate:
      сквозной сценарный прогон: генерируем N задач по разным темам,
      «решаем» эталонным ответом и проверяем, что система засчитывает
      верно. Ловит интеграционные баги между генератором/валидатором/чекером.

Запуск:
    python eval/eval.py --metric checker         # без API-ключа
    python eval/eval.py --metric validity --n 20 # нужен API-ключ
    python eval/eval.py --metric all --n 12
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from schema import TOPICS  # noqa: E402
from checker import check_answer  # noqa: E402

CASES_PATH = os.path.join(os.path.dirname(__file__), "judge_cases.json")


# ── METRIC 2: checker accuracy (offline, без API) ──────────────────────
def metric_checker_accuracy() -> dict:
    with open(CASES_PATH, encoding="utf-8") as f:
        cases = json.load(f)
    tp = tn = fp = fn = 0
    errors = []
    for c in cases:
        pred, _ = check_answer(c["student"], c["reference"], c["answer_type"])
        gold = c["label"]
        if pred and gold:
            tp += 1
        elif not pred and not gold:
            tn += 1
        elif pred and not gold:
            fp += 1
            errors.append(c)
        else:
            fn += 1
            errors.append(c)
    n = len(cases)
    acc = (tp + tn) / n if n else 0.0
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    return {
        "metric": "checker_accuracy",
        "n": n, "accuracy": round(acc, 3),
        "precision": round(prec, 3), "recall": round(rec, 3),
        "f1": round(f1, 3),
        "confusion": {"tp": tp, "tn": tn, "fp": fp, "fn": fn},
        "errors": [{"student": e["student"], "reference": e["reference"],
                    "note": e["note"]} for e in errors],
    }


# ── METRIC 1: validity rate (нужен API) ───────────────────────────────
def metric_validity_rate(n: int) -> dict:
    from generator import generate_task
    per_topic = max(1, n // len(TOPICS))
    total_attempts = 0
    valid_first_try = 0
    eventually_valid = 0
    rejected = 0
    breakdown = {}
    for topic in TOPICS:
        t_valid = t_attempts = 0
        for _ in range(per_topic):
            task, attempts = generate_task(topic, "medium", max_attempts=3)
            total_attempts += len(attempts)
            t_attempts += len(attempts)
            if attempts and attempts[0].valid:
                valid_first_try += 1
            if task is not None:
                eventually_valid += 1
                t_valid += 1
            else:
                rejected += 1
        breakdown[topic] = {"valid": t_valid, "attempts": t_attempts}
    requested = per_topic * len(TOPICS)
    return {
        "metric": "validity_rate",
        "tasks_requested": requested,
        "total_llm_calls": total_attempts,
        "valid_first_try_rate": round(valid_first_try / requested, 3),
        "eventually_valid_rate": round(eventually_valid / requested, 3),
        "rejected": rejected,
        "interpretation": (
            "valid_first_try_rate — насколько часто LLM сразу даёт корректный "
            "эталон; разрыв с eventually_valid_rate — вклад ретраев; "
            "rejected — задачи, которые мы НЕ показали студенту (брак, "
            "пойманный валидатором)."
        ),
        "by_topic": breakdown,
    }


# ── METRIC 3: scenario pass-rate (нужен API) ──────────────────────────
def metric_scenario(n: int) -> dict:
    from generator import generate_task
    passed = total = 0
    failures = []
    per_topic = max(1, n // len(TOPICS))
    for topic in TOPICS:
        for _ in range(per_topic):
            task, _ = generate_task(topic, "easy", max_attempts=3)
            if task is None:
                continue
            total += 1
            # «решаем» эталоном — система обязана засчитать верно
            ok, note = check_answer(task.answer, task.answer, task.answer_type)
            if ok:
                passed += 1
            else:
                failures.append({"topic": topic, "answer": task.answer,
                                 "note": note})
    return {
        "metric": "scenario_pass_rate",
        "n": total,
        "pass_rate": round(passed / total, 3) if total else 0.0,
        "failures": failures,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--metric", choices=["checker", "validity", "scenario", "all"],
                    default="checker")
    ap.add_argument("--n", type=int, default=12,
                    help="сколько задач генерировать для validity/scenario")
    args = ap.parse_args()

    results = {}
    if args.metric in ("checker", "all"):
        results["checker"] = metric_checker_accuracy()
    if args.metric in ("validity", "all"):
        results["validity"] = metric_validity_rate(args.n)
    if args.metric in ("scenario", "all"):
        results["scenario"] = metric_scenario(args.n)

    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
