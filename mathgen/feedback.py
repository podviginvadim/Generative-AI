"""Фидбек студенту.

Когда ответ неверный, LLM объясняет ошибку и даёт подсказку — НО не
раскрывает финальный ответ (если только студент не исчерпал попытки).
Сам вердикт «верно/неверно» сюда не отдаётся на откуп LLM: он уже
вынесен детерминированно в checker.py. LLM отвечает только за объяснение.
"""
from __future__ import annotations

from schema import Task
from llm import complete

SYSTEM = (
    "Ты — доброжелательный преподаватель математики. Объясняешь, где студент "
    "ошибся, и даёшь наводящую подсказку. Пиши по-русски."
)

WRONG_TMPL = """Задача: {statement}
Студент ответил: {student}
Этот ответ НЕВЕРНЫЙ (проверено символьно, не сомневайся в вердикте).

{reveal}

Дай 2–4 предложения: где вероятная ошибка и какая первая подсказка к
правильному ходу. {hint_rule}"""


def feedback_for_wrong(task: Task, student_answer: str,
                       attempts_left: int) -> str:
    if attempts_left > 0:
        reveal = "Правильный ответ пока НЕ показывай."
        hint_rule = "Не раскрывай финальный ответ."
    else:
        reveal = f"Попытки кончились. Правильный ответ: {task.answer}."
        hint_rule = "Теперь можно показать и разобрать правильный ответ."

    prompt = WRONG_TMPL.format(
        statement=task.statement,
        student=student_answer,
        reveal=reveal,
        hint_rule=hint_rule,
    )
    try:
        return complete(prompt, system=SYSTEM, temperature=0.4, max_tokens=300)
    except Exception as e:  # noqa: BLE001
        # фидбек — не критичный путь; не роняем приложение из-за него
        base = "Ответ неверный. " + (task.hints[0] if task.hints else
                                      "Перепроверь ход решения по шагам.")
        if attempts_left <= 0:
            base += f" Правильный ответ: {task.answer}."
        return base + f"  (LLM-фидбек недоступен: {e})"


def praise(task: Task) -> str:
    msg = "Верно! "
    if task.solution_steps:
        msg += "Кратко ход решения: " + "; ".join(task.solution_steps[:3]) + "."
    return msg
