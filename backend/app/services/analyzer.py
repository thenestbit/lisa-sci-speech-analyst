from __future__ import annotations

import json
import logging
import re
from json import JSONDecodeError
from typing import Any, Callable

from pydantic import ValidationError

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[str, int], None]  # (message, percent)

from app.prompts.expert_prompt import (
    build_analysis_prompt,
    build_chunk_summary_prompt,
    build_system_prompt,
)
from app.schemas import AnalysisResult
from app.services.gigachat_client import GigaChatClient, GigaChatError


class AnalysisError(Exception):
    pass


def _strip_markdown_fences(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        # remove opening fence (```json or ```)
        first_newline = stripped.find("\n")
        if first_newline != -1:
            stripped = stripped[first_newline + 1:]
        # remove closing fence
        if stripped.rstrip().endswith("```"):
            stripped = stripped.rstrip()[:-3].rstrip()
    return stripped


def _fix_broken_escapes(text: str) -> str:
    # GigaChat sometimes emits literal backslash+newline instead of \\n inside JSON strings
    return re.sub(r'\\\n', r'\\n', text)


def _extract_json(raw: str) -> dict[str, Any]:
    cleaned = _strip_markdown_fences(raw)
    cleaned = _fix_broken_escapes(cleaned)
    try:
        return json.loads(cleaned)
    except JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise AnalysisError("Модель вернула не-JSON ответ.")
        candidate = cleaned[start : end + 1]
        try:
            return json.loads(candidate)
        except JSONDecodeError as exc:
            logger.error("JSON parse failed. Raw response (first 5000 chars):\n%s", cleaned[:5000])
            raise AnalysisError(
                "Не удалось восстановить корректный JSON из ответа модели."
            ) from exc


def _build_markdown_report(result: AnalysisResult) -> str:
    priority_label = {"high": "Высокий", "medium": "Средний", "low": "Низкий"}
    lines = [
        f"# Итоговая оценка доклада «{result.report_title}»",
        f"\n**Докладчик:** {result.speaker_name}  ",
        f"**Общая оценка:** {result.overall_score} / 100  ",
        f"**Уровень:** {result.level}",
        f"\n## Краткий обзор\n{result.short_summary}",
        f"\n## Научная рецензия\n{result.scientific_review}",
        "\n## Оценка по критериям\n| Критерий | Оценка | Комментарий |\n|---|---|---|",
    ]
    for c in result.criteria:
        lines.append(f"| {c.name} | {c.score}/10 | {c.comment} |")

    if result.strengths:
        lines.append("\n## Сильные стороны")
        for s in result.strengths:
            lines.append(f"- {s}")

    if result.weaknesses:
        lines.append("\n## Слабые стороны")
        for w in result.weaknesses:
            lines.append(f"- {w}")

    if result.tasks_for_speaker:
        lines.append("\n## Задачи докладчику")
        for t in result.tasks_for_speaker:
            lines.append(f"\n**[{priority_label.get(t.priority, t.priority)}]** {t.task}  ")
            lines.append(f"*Почему:* {t.why}  ")
            lines.append(f"*Ожидаемый результат:* {t.expected_result}")

    if result.questions_to_prepare:
        lines.append("\n## Вопросы для подготовки к защите")
        for i, q in enumerate(result.questions_to_prepare, 1):
            lines.append(f"{i}. {q}")

    return "\n".join(lines)


class AnalyzerService:
    def __init__(self, client: GigaChatClient) -> None:
        self.client = client
        self.system_prompt = build_system_prompt()

    def _analyze_chunks(self, chunks: list[str], on_progress: ProgressCallback | None = None) -> str:
        if len(chunks) == 1:
            return chunks[0]

        chunk_summaries: list[str] = []
        for idx, chunk in enumerate(chunks, start=1):
            if on_progress:
                pct = 10 + int((idx - 1) / len(chunks) * 40)
                on_progress(f"Анализ части {idx} из {len(chunks)}...", pct)
            prompt = build_chunk_summary_prompt(chunk, idx, len(chunks))
            reply = self.client.chat(system_prompt=self.system_prompt, user_prompt=prompt, temperature=0.1)
            chunk_summaries.append(reply)

        return "\n\n".join(
            [
                "Сводка по частям документа (JSON-выжимки):",
                *chunk_summaries,
            ]
        )

    def analyze(
        self,
        *,
        speaker_name: str,
        report_title: str,
        extra_context: str,
        strictness: str,
        chunks: list[str],
        on_progress: ProgressCallback | None = None,
    ) -> AnalysisResult:
        try:
            if on_progress:
                on_progress("Подготовка текста документа...", 5)
            prepared_text = self._analyze_chunks(chunks, on_progress=on_progress)

            if on_progress:
                on_progress("Отправка запроса к модели...", 55)
            prompt = build_analysis_prompt(
                text=prepared_text,
                speaker_name=speaker_name,
                report_title=report_title,
                extra_context=extra_context,
                strictness=strictness,
            )
            raw = self.client.chat(system_prompt=self.system_prompt, user_prompt=prompt)

            if on_progress:
                on_progress("Обработка ответа модели...", 85)
            payload = _extract_json(raw)
            if not payload.get("speaker_name"):
                payload["speaker_name"] = speaker_name or "Не указан"
            if not payload.get("report_title"):
                payload["report_title"] = report_title or "Не указано"
            result = AnalysisResult.model_validate(payload)
            result.markdown_report = _build_markdown_report(result)

            if on_progress:
                on_progress("Готово!", 100)
            return result
        except GigaChatError as exc:
            raise AnalysisError(str(exc)) from exc
        except ValidationError as exc:
            raise AnalysisError(f"Модель вернула JSON в неверном формате: {exc}") from exc
