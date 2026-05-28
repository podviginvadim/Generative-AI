"""Streamlit-интерфейс тренажёра.

Запуск:
    streamlit run app.py

Если переменная окружения MATHGEN_DEMO=1 — работает на заранее
заготовленных задачах без обращения к LLM (удобно для записи демо и
для случая, когда нет API-ключа).
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

import streamlit as st  # noqa: E402

from schema import Task, TOPICS, DIFFICULTIES  # noqa: E402
from checker import check_answer  # noqa: E402
from feedback import feedback_for_wrong, praise  # noqa: E402

TOPIC_RU = {
    "derivatives": "Производные",
    "integrals": "Интегралы",
    "linear_equations": "Линейные уравнения",
    "quadratic_equations": "Квадратные уравнения",
    "limits": "Пределы",
    "simplification": "Упрощение выражений",
}
DIFF_RU = {"easy": "лёгкая", "medium": "средняя", "hard": "сложная"}

DEMO = os.environ.get("MATHGEN_DEMO") == "1"

DEMO_TASKS = {
    "derivatives": Task(
        topic="derivatives", difficulty="easy",
        statement="Найдите производную f(x)=x**2*sin(x)",
        answer="2*x*sin(x) + x**2*cos(x)", answer_type="sympy_expr",
        solution_steps=["правило произведения (uv)' = u'v + uv'",
                        "u=x**2, v=sin(x)"],
        hints=["вспомните правило произведения"], valid=True),
    "quadratic_equations": Task(
        topic="quadratic_equations", difficulty="medium",
        statement="Решите уравнение x**2 - 5*x + 6 = 0",
        answer="2, 3", answer_type="set",
        solution_steps=["дискриминант D=1", "x = (5 ± 1)/2"],
        hints=["попробуйте теорему Виета"], valid=True),
}


def get_task(topic: str, difficulty: str):
    if DEMO:
        return DEMO_TASKS.get(topic, DEMO_TASKS["derivatives"]), []
    from generator import generate_task
    return generate_task(topic, difficulty, max_attempts=3)


def main():
    st.set_page_config(page_title="Математический тренажёр", page_icon="🧮")
    st.title("🧮 Тренажёр с автопроверкой")
    st.caption(
        "Задачи генерирует LLM, эталон независимо проверяет SymPy, "
        "а ответ сверяется символьно — поэтому 1/2 и 0.5 засчитываются одинаково."
    )
    if DEMO:
        st.info("Демо-режим: задачи заготовлены, LLM не вызывается.")

    with st.sidebar:
        st.header("Параметры")
        topic = st.selectbox("Тема", TOPICS,
                             format_func=lambda t: TOPIC_RU.get(t, t))
        difficulty = st.selectbox("Сложность", DIFFICULTIES,
                                  index=1,
                                  format_func=lambda d: DIFF_RU.get(d, d))
        max_tries = st.slider("Попыток на задачу", 1, 5, 3)
        if st.button("Сгенерировать задачу", type="primary"):
            with st.spinner("Генерируем и проверяем эталон…"):
                try:
                    task, attempts = get_task(topic, difficulty)
                except Exception as e:  # noqa: BLE001
                    st.error(f"Ошибка генерации: {e}")
                    task, attempts = None, []
            if task is None:
                st.error("Не удалось получить валидную задачу "
                         f"({len(attempts)} попыток забраковано валидатором).")
            else:
                st.session_state.task = task
                st.session_state.tries_left = max_tries
                st.session_state.solved = False
                st.session_state.history = []

    task: Task | None = st.session_state.get("task")
    if not task:
        st.write("👈 Выберите тему и нажмите «Сгенерировать задачу».")
        return

    st.subheader("Задача")
    st.markdown(f"**{task.statement}**")
    if task.hints:
        with st.expander("💡 Подсказка"):
            st.write(task.hints[0])

    if st.session_state.get("solved"):
        st.success(praise(task))
        return

    tries_left = st.session_state.get("tries_left", 3)
    st.caption(f"Осталось попыток: {tries_left}")

    answer = st.text_input("Ваш ответ (синтаксис вида 2*x*cos(x), можно 2x, ^):",
                           key="answer_input")
    if st.button("Проверить") and answer:
        ok, note = check_answer(answer, task.answer, task.answer_type)
        st.session_state.history.append((answer, ok))
        if ok:
            st.session_state.solved = True
            st.success(praise(task))
            st.rerun()
        else:
            st.session_state.tries_left = tries_left - 1
            fb = feedback_for_wrong(task, answer, st.session_state.tries_left)
            st.error("Неверно.")
            st.write(fb)
            if st.session_state.tries_left <= 0:
                st.session_state.solved = False
            st.rerun()

    if st.session_state.get("history"):
        with st.expander("История попыток"):
            for a, ok in st.session_state.history:
                st.write(("✅ " if ok else "❌ ") + f"`{a}`")


if __name__ == "__main__":
    main()
