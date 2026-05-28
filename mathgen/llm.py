"""Тонкая обёртка над GigaChat API.

Единственный поддерживаемый провайдер — GigaChat (Сбер). Ключи и
параметры берутся из переменных окружения:

  GIGACHAT_CREDENTIALS  — Authorization Key из developers.sber.ru
                          (длинная base64-строка вида MWE1MWVm...).
  GIGACHAT_SCOPE        — GIGACHAT_API_PERS (физлицо, free) либо
                          GIGACHAT_API_B2B  (юрлицо).
  GIGACHAT_MODEL        — GigaChat / GigaChat-Pro / GigaChat-Max.
  GIGACHAT_VERIFY_SSL   — "1" включить проверку сертификата (нужно
                          поставить корневой сертификат НУЦ Минцифры);
                          "0" — выключить, для локальной разработки.

Модуль вынесен отдельно, чтобы остальной код не зависел от способа
обращения к LLM и легко тестировался с заглушкой.
"""
from __future__ import annotations

import os


class LLMError(RuntimeError):
    """Любая проблема, связанная с вызовом LLM (нет ключа, сеть, SDK)."""


def complete(prompt: str, system: str = "", temperature: float = 0.7,
             max_tokens: int = 1200) -> str:
    """Возвращает текстовый ответ модели на одиночный промпт."""
    try:
        from gigachat import GigaChat
        from gigachat.models import Chat, Messages, MessagesRole
    except ImportError as e:
        raise LLMError("pip install gigachat") from e

    creds = os.environ.get("GIGACHAT_CREDENTIALS")
    if not creds:
        raise LLMError("не задан GIGACHAT_CREDENTIALS")
    scope = os.environ.get("GIGACHAT_SCOPE", "GIGACHAT_API_PERS")
    model = os.environ.get("GIGACHAT_MODEL", "GigaChat")
    verify = os.environ.get("GIGACHAT_VERIFY_SSL", "0") == "1"

    sys_msg = system or "Ты — генератор корректных математических задач."
    with GigaChat(credentials=creds, scope=scope, model=model,
                  verify_ssl_certs=verify) as client:
        response = client.chat(Chat(
            messages=[
                Messages(role=MessagesRole.SYSTEM, content=sys_msg),
                Messages(role=MessagesRole.USER, content=prompt),
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        ))
    return response.choices[0].message.content or ""
