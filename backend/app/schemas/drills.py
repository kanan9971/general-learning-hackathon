"""Timed desk maths drill contracts. Questions go out without answers; solutions come back with the result."""
from typing import Literal

from pydantic import BaseModel, Field

from .common import Level

DrillMode = Literal["sprint", "test"]
DrillTopic = Literal["arithmetic", "percent_bp", "duration", "dv01", "carry", "fx", "options", "probability"]


class DrillPrompt(BaseModel):
    topic: DrillTopic
    prompt: str
    unit: str


class StartDrillRequest(BaseModel):
    mode: DrillMode
    level: Level = "beginner"
    topics: list[DrillTopic] = Field(default_factory=list)  # sprint only; empty = every desk topic


class Drill(BaseModel):
    drill_id: str
    mode: DrillMode
    seconds: int
    questions: list[DrillPrompt]


class FinishDrillRequest(BaseModel):
    drill_id: str = Field(max_length=1000)
    answers: list[float | None] = Field(max_length=100)  # one per question reached, null = skipped


class DrillItem(BaseModel):
    prompt: str
    unit: str
    given: float | None
    answer: float
    verdict: Literal["correct", "wrong", "skipped"]
    solution: str


class TopicScore(BaseModel):
    topic: DrillTopic
    title: str
    correct: int
    seen: int


class DrillResult(BaseModel):
    mode: DrillMode
    correct: int
    answered: int
    seen: int
    seconds: int  # time actually taken, capped at the limit
    counted: bool  # false when handed in late or twice
    is_best: bool
    by_topic: list[TopicScore]
    items: list[DrillItem]


class DrillRun(BaseModel):
    mode: DrillMode
    level: Level
    correct: int
    answered: int
    seen: int
    seconds: int
    finished_at: str


class DrillTopicOption(BaseModel):
    id: DrillTopic
    title: str


class DrillSummary(BaseModel):
    topics: list[DrillTopicOption]
    best: dict[DrillMode, int | None]
    recent: list[DrillRun]  # newest first
    by_topic: list[TopicScore]  # over the recent runs, weakest first
