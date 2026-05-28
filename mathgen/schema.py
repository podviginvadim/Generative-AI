"""Схема учебной задачи.

Генератор обязан возвращать JSON ровно с этими полями. Любое
расхождение со схемой считается невалидной задачей и отбраковывается
до того, как задача попадёт студенту.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Literal, Optional
import json

# Поддерживаемые типы ответа. От типа зависит способ детерминированной сверки.
AnswerType = Literal["sympy_expr", "number", "set", "interval"]

DIFFICULTIES = ("easy", "medium", "hard")

# Темы, под которые заточены промпты генератора и валидатор.
TOPICS = (
    "derivatives",       # производные
    "integrals",         # неопределённые интегралы
    "linear_equations",  # линейные уравнения
    "quadratic_equations",  # квадратные уравнения
    "limits",            # пределы
    "simplification",    # упрощение выражений
)


@dataclass
class Task:
    topic: str
    difficulty: str
    statement: str           # условие задачи (человекочитаемое)
    answer: str              # эталонный ответ в синтаксисе SymPy
    answer_type: str         # один из AnswerType
    variable: str = "x"      # имя переменной в задаче
    solution_steps: list[str] = field(default_factory=list)
    hints: list[str] = field(default_factory=list)

    # Заполняется валидатором, не генератором:
    valid: Optional[bool] = None
    validation_note: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "Task":
        allowed = {
            "topic", "difficulty", "statement", "answer", "answer_type",
            "variable", "solution_steps", "hints",
        }
        clean = {k: v for k, v in d.items() if k in allowed}
        return Task(**clean)


def schema_for_prompt() -> str:
    """Кусок JSON-схемы, который подставляется в промпт генератора."""
    return json.dumps(
        {
            "topic": "<one of: %s>" % ", ".join(TOPICS),
            "difficulty": "<one of: easy, medium, hard>",
            "statement": "<задача словами, на русском>",
            "answer": "<эталонный ответ в синтаксисе SymPy, напр. 2*x*cos(x)>",
            "answer_type": "<one of: sympy_expr, number, set, interval>",
            "variable": "<имя переменной, обычно x>",
            "solution_steps": ["<шаг 1>", "<шаг 2>"],
            "hints": ["<подсказка без раскрытия ответа>"],
        },
        ensure_ascii=False,
        indent=2,
    )
