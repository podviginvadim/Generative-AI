"""Детерминированная сверка ответов через SymPy.

Это ядро проекта. Никакая LLM здесь не участвует: вердикт «верно/неверно»
выносится символьно, поэтому 1/2, 0.5 и sin(x)**2+cos(x)**2 → 1
распознаются как эквивалентные формы.
"""
from __future__ import annotations

import sympy as sp
from sympy.parsing.sympy_parser import (
    parse_expr,
    standard_transformations,
    implicit_multiplication_application,
    convert_xor,
)

# Разрешаем студенту писать 2x вместо 2*x и ^ вместо **.
_TRANSFORMS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)


def _normalize(raw: str) -> str:
    """Приводим пользовательский ввод к синтаксису, понятному парсеру."""
    s = (raw or "").strip()
    s = s.replace(",", ".")        # десятичная запятая → точка
    s = s.replace("−", "-")        # юникодный минус → ASCII
    s = s.replace("∞", "oo")       # бесконечность → SymPy oo
    return s


def parse(raw: str):
    """Безопасный разбор выражения. Бросает ValueError при мусоре."""
    s = _normalize(raw)
    if not s:
        raise ValueError("пустой ответ")
    try:
        return parse_expr(s, transformations=_TRANSFORMS, evaluate=True)
    except Exception as e:  # noqa: BLE001 - хотим единый тип ошибки наружу
        raise ValueError(f"не удалось разобрать выражение: {e}") from e


def check_expr(student: str, reference: str) -> bool:
    """Сравнение символьных выражений: равны ли тождественно."""
    a = parse(student)
    b = parse(reference)
    diff = sp.simplify(a - b)
    if diff == 0:
        return True
    # Запасной путь: численная проверка в нескольких точках
    # (на случай, когда simplify не доводит до нуля).
    try:
        return bool(sp.nsimplify(diff) == 0)
    except Exception:  # noqa: BLE001
        return _numeric_equal(a, b)


def _numeric_equal(a, b, points=(-3.1, -1.3, 0.7, 2.2, 4.5)) -> bool:
    syms = sorted((a.free_symbols | b.free_symbols), key=str)
    if not syms:
        try:
            return abs(complex(a) - complex(b)) < 1e-9
        except Exception:  # noqa: BLE001
            return False
    x = syms[0]
    for p in points:
        try:
            av = complex(a.subs(x, p))
            bv = complex(b.subs(x, p))
        except Exception:  # noqa: BLE001
            return False
        if abs(av - bv) > 1e-6:
            return False
    return True


def check_number(student: str, reference: str, tol: float = 1e-6) -> bool:
    a = parse(student)
    b = parse(reference)
    try:
        return abs(float(a) - float(b)) < tol
    except Exception:  # noqa: BLE001
        return check_expr(student, reference)


def check_set(student: str, reference: str) -> bool:
    """Сравнение множеств корней, напр. {-2, 3} или -2, 3."""
    def to_set(raw: str):
        # Сначала режем по разделителям множества, потом нормализуем каждый
        # элемент по отдельности — иначе правило «запятая→точка» съест
        # разделители вида {3,-2}.
        s = (raw or "").strip().strip("{}[]() ")
        parts = [p for p in s.replace(";", ",").split(",") if p.strip()]
        return frozenset(sp.simplify(parse(p)) for p in parts)
    a, b = to_set(student), to_set(reference)
    if a == b:
        return True
    # Поэлементная символьная сверка на случай разных форм записи корней.
    if len(a) != len(b):
        return False
    b_list = list(b)
    for el in a:
        match = next((i for i, x in enumerate(b_list)
                      if sp.simplify(el - x) == 0), None)
        if match is None:
            return False
        b_list.pop(match)
    return True


def check_answer(student: str, reference: str, answer_type: str) -> tuple[bool, str]:
    """Единая точка входа. Возвращает (верно?, пояснение для логов)."""
    try:
        if answer_type == "number":
            ok = check_number(student, reference)
        elif answer_type == "set":
            ok = check_set(student, reference)
        else:  # sympy_expr, interval и прочее сводим к символьной сверке
            ok = check_expr(student, reference)
        return ok, "ok"
    except ValueError as e:
        return False, f"parse_error: {e}"
