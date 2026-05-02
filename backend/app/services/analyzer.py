from __future__ import annotations

import json
from json import JSONDecodeError
from typing import Any

from pydantic import ValidationError

from app.prompts.expert_prompt import (
    build_analysis_prompt,
    build_chunk_summary_prompt,
    build_system_prompt,
)
from app.schemas import AnalysisResult
from app.services.gigachat_client import GigaChatClient, GigaChatError


class AnalysisError(Exception):
    pass


def _extract_json(raw: str) -> dict[str, Any]:
    try:
        return json.loads(raw)
    except JSONDecodeError:
        start = raw.find("{")
        end = raw.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise AnalysisError("Модель вернула не-JSON ответ.")
        candidate = raw[start : end + 1]
        try:
            return json.loads(candidate)
        except JSONDecodeError as exc:
            raise AnalysisError(
                "Не удалось восстановить корректный JSON из ответа модели."
            ) from exc


class AnalyzerService:
    def __init__(self, client: GigaChatClient) -> None:
        self.client = client
        self.system_prompt = build_system_prompt()

    def _analyze_chunks(self, chunks: list[str]) -> str:
        if len(chunks) == 1:
            return chunks[0]

        chunk_summaries: list[str] = []
        for idx, chunk in enumerate(chunks, start=1):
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
    ) -> AnalysisResult:
        try:
            prepared_text = self._analyze_chunks(chunks)
            prompt = build_analysis_prompt(
                text=prepared_text,
                speaker_name=speaker_name,
                report_title=report_title,
                extra_context=extra_context,
                strictness=strictness,
            )
            raw = self.client.chat(system_prompt=self.system_prompt, user_prompt=prompt)
            payload = _extract_json(raw)
            if not payload.get("speaker_name"):
                payload["speaker_name"] = speaker_name or "Не указан"
            if not payload.get("report_title"):
                payload["report_title"] = report_title or "Не указано"
            return AnalysisResult.model_validate(payload)
        except GigaChatError as exc:
            raise AnalysisError(str(exc)) from exc
        except ValidationError as exc:
            raise AnalysisError(f"Модель вернула JSON в неверном формате: {exc}") from exc
