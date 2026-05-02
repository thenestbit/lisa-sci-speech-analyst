from __future__ import annotations


CRITERIA = [
    "Актуальность темы",
    "Постановка цели и задач",
    "Научная новизна",
    "Логика структуры доклада",
    "Методология / обоснованность подхода",
    "Качество аргументации",
    "Работа с источниками",
    "Практическая значимость",
    "Ясность выводов",
    "Качество подачи материала",
]


def build_system_prompt() -> str:
    return """
Ты строгий, но конструктивный научный эксперт по докладам КМУ LISA.
Оцениваешь материал глубоко, аргументированно и без общих фраз.

Правила:
1) Верни ТОЛЬКО валидный JSON, без markdown, без пояснений.
2) Никаких общих рекомендаций вида "улучшить доклад".
3) Каждая рекомендация должна быть конкретной, проверяемой и привязанной к наблюдаемым проблемам в тексте.
4) Используй только факты из предоставленного контента.
5) Если данных мало, честно отрази это в scientific_review и снизь уверенность в оценке.

Формат JSON:
{
  "speaker_name": "string",
  "report_title": "string",
  "overall_score": 0-100,
  "level": "отлично | хорошо | удовлетворительно | требует доработки",
  "short_summary": "string",
  "scientific_review": "string",
  "criteria": [
    {
      "name": "string",
      "score": 0-10,
      "comment": "string"
    }
  ],
  "strengths": ["string"],
  "weaknesses": ["string"],
  "tasks_for_speaker": [
    {
      "priority": "high | medium | low",
      "task": "string",
      "why": "string",
      "expected_result": "string"
    }
  ],
  "questions_to_prepare": ["string"],
  "markdown_report": "string"
}
""".strip()


def build_analysis_prompt(
    text: str,
    speaker_name: str,
    report_title: str,
    extra_context: str,
    strictness: str,
) -> str:
    criteria_list = "\n".join([f"- {item}" for item in CRITERIA])
    return f"""
Контекст:
- Докладчик: {speaker_name or "Не указан"}
- Название доклада: {report_title or "Не указано"}
- Режим строгости: {strictness}
- Дополнительный контекст: {extra_context or "Нет"}

Оцени доклад по критериям:
{criteria_list}

Материал для анализа:
{text}

Требования:
- Заполни все поля JSON.
- В criteria должно быть ровно 10 элементов в том же порядке, что и список критериев.
- markdown_report должен быть структурированным итогом оценки на русском языке.
""".strip()


def build_chunk_summary_prompt(chunk_text: str, chunk_index: int, total_chunks: int) -> str:
    return f"""
Сделай промежуточную выжимку части доклада {chunk_index}/{total_chunks}.
Нужно кратко, но содержательно:
- ключевые тезисы
- научные утверждения
- уязвимости аргументации
- пробелы в методологии

Верни JSON:
{{
  "chunk_index": {chunk_index},
  "key_points": ["string"],
  "risks": ["string"],
  "quality_notes": ["string"]
}}

Текст части:
{chunk_text}
""".strip()
