"""Генератор задач.

Просит LLM вернуть строгий JSON по схеме, парсит его, прогоняет через
независимый валидатор и при необходимости повторяет генерацию. Наружу
отдаются только валидные задачи.
"""
from __future__ import annotations

import json
import re

from schema import Task, schema_for_prompt, TOPICS, DIFFICULTIES
from validator import validate
from llm import complete

SYSTEM = (
    "Ты генерируешь учебные задачи по математике для студентов. "
    "Отвечаешь СТРОГО одним JSON-объектом без markdown-ограждений и без "
    "пояснений до или после. Эталонный ответ записывай в синтаксисе SymPy "
    "(например: 2*x*cos(x), x**2, sqrt(5)). В поле statement обязательно "
    "указывай функцию/уравнение в явном виде f(x)=... или ...=0, чтобы её "
    "можно было распарсить."
)

PROMPT_TMPL = """Сгенерируй ОДНУ задачу по теме «{topic}», сложность «{difficulty}».

Верни JSON ровно такой структуры:
{schema}

Требования:
- statement на русском, но формула — в синтаксисе SymPy.
- answer — единственный эталонный ответ, тоже в синтаксисе SymPy.
- для уравнений answer_type = "set" и перечисли все корни через запятую.
- для производных/интегралов/упрощений answer_type = "sympy_expr".
- НЕ добавляй ничего, кроме JSON.
"""


def _extract_json(text: str) -> dict:
    """Достаём JSON даже если модель обернула его в ```json ... ```."""
    text = text.strip()
    text = re.sub(r"^```(json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    # на случай ведущего/хвостового текста — берём первый {...} блок
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("в ответе модели нет JSON")
    return json.loads(text[start:end + 1])


def _source_expr_from_statement(statement: str) -> str | None:
    from validator import _extract_function
    return _extract_function(statement)


def generate_task(topic: str, difficulty: str, max_attempts: int = 3
                  ) -> tuple[Task | None, list[Task]]:
    """Возвращает (валидная_задача | None, все_попытки).

    Список попыток нужен для эвала: по нему считаем долю брака LLM.
    """
    if topic not in TOPICS:
        raise ValueError(f"неизвестная тема: {topic}")
    if difficulty not in DIFFICULTIES:
        raise ValueError(f"неизвестная сложность: {difficulty}")

    prompt = PROMPT_TMPL.format(
        topic=topic, difficulty=difficulty, schema=schema_for_prompt()
    )
    attempts: list[Task] = []
    for _ in range(max_attempts):
        raw = complete(prompt, system=SYSTEM, temperature=0.8)
        try:
            data = _extract_json(raw)
            task = Task.from_dict(data)
        except (ValueError, json.JSONDecodeError, TypeError) as e:
            stub = Task(topic=topic, difficulty=difficulty,
                        statement="(не распарсилось)", answer="",
                        answer_type="sympy_expr")
            stub.valid = False
            stub.validation_note = f"json_error: {e}"
            attempts.append(stub)
            continue

        task = validate(task, source_expr=_source_expr_from_statement(task.statement))
        attempts.append(task)
        if task.valid:
            return task, attempts

    return None, attempts
