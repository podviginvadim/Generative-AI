"""Оффлайн-демо ядра без API-ключа и без Streamlit.

Прогоняет полный цикл на заготовленных задачах:
  генерация (заглушка) → независимая валидация → проверка ответа → фидбек.

Запуск:
    python demo_offline.py

Нужно, чтобы проверяющий мог за 5 секунд убедиться, что ядро работает,
даже не настраивая ключи.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from schema import Task  # noqa: E402
from validator import validate  # noqa: E402
from checker import check_answer  # noqa: E402

SAMPLES = [
    # (задача, "ответ студента", ожидаем-верно?)
    (Task(topic="derivatives", difficulty="easy",
          statement="Найдите производную f(x)=x**2*sin(x)",
          answer="2*x*sin(x) + x**2*cos(x)", answer_type="sympy_expr"),
     "2x*sin(x) + x^2*cos(x)", True),
    (Task(topic="derivatives", difficulty="easy",
          statement="Найдите производную f(x)=x**2*sin(x)",
          answer="2*x*sin(x) + x**2*cos(x)", answer_type="sympy_expr"),
     "2*x*sin(x)", False),
    (Task(topic="quadratic_equations", difficulty="medium",
          statement="Решите уравнение x**2 - 5*x + 6 = 0",
          answer="2, 3", answer_type="set"),
     "3, 2", True),
    # сюда специально кладём задачу с ВРАНЬЁМ LLM в эталоне
    (Task(topic="quadratic_equations", difficulty="medium",
          statement="Решите уравнение x**2 - 5*x + 6 = 0",
          answer="2, 4", answer_type="set"),
     "—", None),
]


def main():
    print("=" * 60)
    print("ОФФЛАЙН-ДЕМО: генерация → валидация → проверка → фидбек")
    print("=" * 60)
    for i, (task, student, _) in enumerate(SAMPLES, 1):
        print(f"\n[{i}] Тема: {task.topic}")
        print(f"    Условие: {task.statement}")
        print(f"    Эталон от 'LLM': {task.answer}")

        validate(task, source_expr=None if task.topic.endswith("equations")
                 else _src(task))
        if not task.valid:
            print(f"    ⛔ ВАЛИДАТОР ОТБРАКОВАЛ задачу: {task.validation_note}")
            print("       (студенту такая задача НЕ показывается)")
            continue
        print(f"    ✅ Валидатор подтвердил эталон ({task.validation_note})")

        ok, note = check_answer(student, task.answer, task.answer_type)
        verdict = "ВЕРНО" if ok else "НЕВЕРНО"
        print(f"    Ответ студента: {student!r} → {verdict}")


def _src(task: Task):
    from validator import _extract_function
    return _extract_function(task.statement)


if __name__ == "__main__":
    main()
