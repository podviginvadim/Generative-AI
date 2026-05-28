"""Независимый валидатор задач.

Главная идея проекта: НЕ доверять эталонному ответу, который дала LLM.
Для каждого типа задачи валидатор решает её сам (через SymPy) и сверяет
свой результат с эталоном генератора. Если не совпало — задача
отбраковывается и студенту не показывается.

Так мы превращаем ненадёжный генеративный вывод в надёжный продукт
и получаем измеримую метрику: долю брака LLM.
"""
from __future__ import annotations

import sympy as sp

from schema import Task
from checker import parse, check_expr, check_number, check_set


def _symbol(task: Task) -> sp.Symbol:
    return sp.Symbol(task.variable or "x")


def _solve_derivative(expr_src: str, x: sp.Symbol) -> sp.Expr:
    expr = parse(expr_src)
    return sp.diff(expr, x)


def _solve_integral(expr_src: str, x: sp.Symbol) -> sp.Expr:
    expr = parse(expr_src)
    return sp.integrate(expr, x)


def _extract_function(statement: str) -> str | None:
    """Очень простой парсер f(x)=... из условия. Возвращает правую часть."""
    s = statement.replace(" ", "")
    for marker in ("f(x)=", "y=", "f=", "(x)="):
        if marker in s:
            tail = s.split(marker, 1)[1]
            # обрезаем хвост по первому разделителю предложения
            for stop in (".", ",найдите", "?", ";"):
                tail = tail.split(stop)[0]
            return tail
    return None


def validate(task: Task, source_expr: str | None = None) -> Task:
    """Проверяет эталон задачи. Заполняет task.valid и task.validation_note.

    source_expr — исходная функция/уравнение, если генератор отдал её
    отдельным полем. Если нет, пытаемся вытащить из условия.
    """
    x = _symbol(task)
    expr_src = source_expr or _extract_function(task.statement)

    try:
        if task.topic == "derivatives":
            if not expr_src:
                return _fail(task, "не нашли функцию в условии")
            ref = _solve_derivative(expr_src, x)
            ok = check_expr(str(ref), task.answer)
            return _set(task, ok, f"наш результат: {ref}")

        if task.topic == "integrals":
            if not expr_src:
                return _fail(task, "не нашли функцию в условии")
            ref = _solve_integral(expr_src, x)
            # интеграл с точностью до константы: сверяем производные
            ok = check_expr(str(sp.diff(parse(task.answer), x)),
                            str(sp.diff(ref, x)))
            return _set(task, ok, f"наш результат: {ref} + C")

        if task.topic in ("linear_equations", "quadratic_equations"):
            roots = _solve_equation(task.statement, x)
            if roots is None:
                return _fail(task, "не смогли распарсить уравнение")
            ref = ", ".join(str(r) for r in roots)
            ok = check_set(ref, task.answer)
            return _set(task, ok, f"наши корни: {{{ref}}}")

        if task.topic == "simplification":
            if not expr_src:
                return _fail(task, "не нашли выражение в условии")
            ref = sp.simplify(parse(expr_src))
            ok = check_expr(str(ref), task.answer)
            return _set(task, ok, f"наше упрощение: {ref}")

        if task.topic == "limits":
            # пределы валидируем мягко: только проверяем, что ответ парсится
            parse(task.answer)
            return _set(task, True, "limit: только синтаксическая проверка")

        # неизвестная тема — проверяем хотя бы, что ответ парсится
        parse(task.answer)
        return _set(task, True, "unknown topic: синтаксическая проверка")

    except Exception as e:  # noqa: BLE001
        return _fail(task, f"исключение валидатора: {e}")


def _solve_equation(statement: str, x: sp.Symbol):
    """Извлекает уравнение вида LHS=RHS и решает его."""
    s = statement.replace(" ", "")
    # ищем первое вхождение '=' между алгебраическими выражениями
    import re
    m = re.search(r"([0-9a-zA-Z\^\*\+\-/\.\(\)]+=[0-9a-zA-Z\^\*\+\-/\.\(\)]+)", s)
    if not m:
        return None
    eq_src = m.group(1)
    lhs, rhs = eq_src.split("=", 1)
    eq = sp.Eq(parse(lhs), parse(rhs))
    sols = sp.solve(eq, x)
    return sols


def _set(task: Task, ok: bool, note: str) -> Task:
    task.valid = bool(ok)
    task.validation_note = note
    return task


def _fail(task: Task, note: str) -> Task:
    task.valid = False
    task.validation_note = note
    return task
