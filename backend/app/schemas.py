from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


StrictnessType = Literal["soft", "normal", "strict"]
PriorityType = Literal["high", "medium", "low"]


class Criterion(BaseModel):
    name: str
    score: int = Field(ge=0, le=10)
    comment: str


class TaskForSpeaker(BaseModel):
    priority: PriorityType
    task: str
    why: str
    expected_result: str


class AnalysisResult(BaseModel):
    speaker_name: str
    report_title: str
    overall_score: int = Field(ge=0, le=100)
    level: Literal["отлично", "хорошо", "удовлетворительно", "требует доработки"]
    short_summary: str
    scientific_review: str
    criteria: list[Criterion]
    strengths: list[str]
    weaknesses: list[str]
    tasks_for_speaker: list[TaskForSpeaker]
    questions_to_prepare: list[str]
    markdown_report: str = ""


class HealthResponse(BaseModel):
    status: str
    mode: Literal["gigachat", "mock"]
