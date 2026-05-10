from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from typing import Any

import requests

from app.config import settings


class GigaChatError(Exception):
    pass


@dataclass
class TokenCache:
    access_token: str = ""
    expires_at: float = 0.0

    def is_valid(self) -> bool:
        return bool(self.access_token) and time.time() < self.expires_at - 20


class GigaChatClient:
    OAUTH_URL = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
    CHAT_URL = "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"

    def __init__(self) -> None:
        self._token_cache = TokenCache()
        self._session = requests.Session()
        self._session.verify = settings.gigachat_verify_ssl

    @property
    def is_mock_mode(self) -> bool:
        return not bool(settings.gigachat_credentials)

    def _get_access_token(self) -> str:
        if self._token_cache.is_valid():
            return self._token_cache.access_token

        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
            "RqUID": str(uuid.uuid4()),
            "Authorization": f"Basic {settings.gigachat_credentials}",
        }
        response = self._session.post(
            self.OAUTH_URL,
            data={"scope": settings.gigachat_scope},
            headers=headers,
            timeout=settings.request_timeout_seconds,
        )
        if not response.ok:
            raise GigaChatError(
                f"Не удалось получить access_token GigaChat (HTTP {response.status_code})."
            )

        payload = response.json()
        token = payload.get("access_token")
        expires_at_ms = payload.get("expires_at", 0)
        if not token:
            raise GigaChatError("GigaChat не вернул access_token.")

        self._token_cache = TokenCache(
            access_token=token,
            expires_at=float(expires_at_ms) / 1000 if expires_at_ms else time.time() + 1700,
        )
        return token

    def chat(self, *, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:
        if self.is_mock_mode:
            return self._mock_response()

        try:
            token = self._get_access_token()
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }
            body: dict[str, Any] = {
                "model": settings.gigachat_model,
                "temperature": temperature,
                "max_tokens": settings.max_tokens,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }
            response = self._session.post(
                self.CHAT_URL,
                json=body,
                headers=headers,
                timeout=settings.request_timeout_seconds,
            )
            if not response.ok:
                raise GigaChatError(
                    f"Ошибка GigaChat при генерации (HTTP {response.status_code})."
                )
            payload = response.json()
            return payload["choices"][0]["message"]["content"]
        except requests.RequestException as exc:
            raise GigaChatError("Сеть недоступна или GigaChat API временно не отвечает.") from exc
        except (KeyError, IndexError, TypeError) as exc:
            raise GigaChatError("Неожиданный формат ответа GigaChat API.") from exc

    def _mock_response(self) -> str:
        return """
{
  "speaker_name": "Демо-докладчик",
  "report_title": "Демо-анализ",
  "overall_score": 74,
  "level": "хорошо",
  "short_summary": "Доклад демонстрирует практическую направленность, но требует усиления научной новизны и логики обоснования.",
  "scientific_review": "Материал понятен и структурирован, но часть утверждений не подтверждена ссылками и сравнением с аналогами. Методология заявлена кратко, без достаточной детализации ограничений и воспроизводимости.",
  "criteria": [
    {"name": "Актуальность темы", "score": 8, "comment": "Тема соответствует современным задачам предметной области."},
    {"name": "Постановка цели и задач", "score": 7, "comment": "Цель обозначена, но задачи сформулированы неоднородно."},
    {"name": "Научная новизна", "score": 6, "comment": "Новизна заявлена, но недостаточно подтверждена сравнением с работами-аналоги."},
    {"name": "Логика структуры доклада", "score": 7, "comment": "Есть последовательность, но переходы между разделами резкие."},
    {"name": "Методология / обоснованность подхода", "score": 7, "comment": "Подход рабочий, однако не раскрыты ограничения и условия применимости."},
    {"name": "Качество аргументации", "score": 7, "comment": "Аргументы в целом убедительны, но часть выводов опирается на частные примеры."},
    {"name": "Работа с источниками", "score": 6, "comment": "Ссылки есть, но обзор литературы поверхностный."},
    {"name": "Практическая значимость", "score": 8, "comment": "Практическое применение показано на понятном сценарии."},
    {"name": "Ясность выводов", "score": 7, "comment": "Выводы читаемы, но не все привязаны к метрикам."},
    {"name": "Качество подачи материала", "score": 8, "comment": "Материал подан доступно и в целом академично."}
  ],
  "strengths": [
    "Четко обозначена прикладная ценность результата.",
    "Использована понятная структура из введения, метода и выводов.",
    "Терминология преимущественно корректна."
  ],
  "weaknesses": [
    "Недостаточно доказательств научной новизны относительно близких работ.",
    "Слабо раскрыты ограничения метода и потенциальные риски.",
    "Не хватает количественных метрик в итоговых выводах."
  ],
  "tasks_for_speaker": [
    {
      "priority": "high",
      "task": "Добавить сравнение с минимум тремя релевантными научными источниками за последние 3 года.",
      "why": "Это необходимо для подтверждения новизны и позиции работы относительно существующих подходов.",
      "expected_result": "В разделе обзора появится таблица сравнения с критериями и явным отличием предлагаемого решения."
    },
    {
      "priority": "medium",
      "task": "Расширить описание методологии: данные, этапы, ограничения и условия применимости.",
      "why": "Без этого сложно оценить воспроизводимость и валидность результатов.",
      "expected_result": "Появится отдельный подраздел с алгоритмом, входными данными и ограничениями метода."
    },
    {
      "priority": "low",
      "task": "Уточнить финальные выводы количественными метриками.",
      "why": "Метрики делают выводы проверяемыми и убедительными.",
      "expected_result": "В выводах будут перечислены численные показатели и интерпретация их значений."
    }
  ],
  "questions_to_prepare": [
    "Чем ваше решение принципиально отличается от трех наиболее близких работ?",
    "Как меняются результаты при изменении исходных допущений?",
    "Какие ограничения у метода и где он может дать некорректные результаты?"
  ],
  "markdown_report": "# Экспертная оценка\\n\\nОбщая оценка: **74/100 (хорошо)**.\\n\\nМатериал практико-ориентированный, но требует усиления научной доказательности, обзора источников и количественной верификации выводов."
}
""".strip()
