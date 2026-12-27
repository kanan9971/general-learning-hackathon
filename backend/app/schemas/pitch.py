"""Mock trade pitch: a structured idea, a 90-second pitch, three pushbacks, then a scorecard."""
from typing import Literal

from pydantic import BaseModel, Field

from .common import DataMode, Level
from .markets import Headline, Move

PitchKind = Literal["long", "short", "macro"]
PitchAngle = Literal["priced_in", "catalyst", "risk", "opposite", "expression"]
PitchStatus = Literal["questioning", "awaiting_score", "scored"]
CRITERIA = ("structure", "catalyst", "priced_in", "risk", "pushback")


class PitchStructure(BaseModel):
    kind: PitchKind
    instrument: str = Field(min_length=2, max_length=80)
    symbol: str | None = Field(default=None, max_length=12)  # set when picked from the live list
    direction: Literal["up", "down"]  # which way the quoted level must move for the trade to work
    thesis: str = Field(min_length=20, max_length=600)
    catalyst: str = Field(min_length=10, max_length=400)
    priced_in: str = Field(min_length=10, max_length=400)
    entry: float
    target: float
    stop: float
    timeframe: str = Field(min_length=2, max_length=60)
    risks: str = Field(min_length=10, max_length=400)
    expression: str = Field(min_length=2, max_length=300)


class StartPitchRequest(BaseModel):
    structure: PitchStructure
    pitch: str = Field(min_length=40, max_length=3000)
    level: Level = "beginner"


class ReplyRequest(BaseModel):
    turn: int = Field(ge=0, le=2)  # which question this answers; a repeat is ignored, never double-counted
    reply: str = Field(min_length=10, max_length=1500)


class PitchTurn(BaseModel):
    angle: PitchAngle
    question: str
    reply: str | None = None


class LevelCheck(BaseModel):
    """Deterministic: does the entry/target/stop make sense, and what does it pay for the risk?"""
    ok: bool
    reward_to_risk: float | None = None
    problem: str | None = None


class CriterionScore(BaseModel):
    id: Literal["structure", "catalyst", "priced_in", "risk", "pushback"]
    title: str
    score: int = Field(ge=0, le=4)
    comment: str


class PitchScorecard(BaseModel):
    score: int  # 0-100, computed server-side
    criteria: list[CriterionScore]
    strengths: list[str]
    gaps: list[str]
    drill_next: str


class Pitch(BaseModel):
    id: str
    status: PitchStatus
    structure: PitchStructure
    pitch: str
    turns: list[PitchTurn]
    total_turns: int
    check: LevelCheck
    scorecard: PitchScorecard | None = None
    created_at: str


class PitchSummary(BaseModel):
    id: str
    status: PitchStatus
    kind: PitchKind
    instrument: str
    score: int | None
    created_at: str


class PitchSetup(BaseModel):
    """What the learner can pitch from: today's real levels and headlines."""
    seconds: int
    reply_seconds: int
    instruments: list[Move]
    headlines: list[Headline]
    as_of: str | None
    data_mode: DataMode
    recent: list[PitchSummary]
