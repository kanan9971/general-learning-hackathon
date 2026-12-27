"""The signed-in learner: profile, plan and AI usage. Plan limits are data, so new plans need no code."""
from pydantic import BaseModel, Field

from .common import Level
from .markets import SectionId


class Placement(BaseModel):
    level: Level
    focus_concept_ids: list[str] = Field(default_factory=list, max_length=20)
    percent: int = Field(ge=0, le=100)
    answered_at: str = Field(max_length=40)


class Interests(BaseModel):
    sections: list[SectionId] = Field(default_factory=list, max_length=20)
    watch: list[str] = Field(default_factory=list, max_length=10)


class Profile(BaseModel):
    level: Level = "beginner"
    onboarded: bool = False
    placement: Placement | None = None
    interests: Interests | None = None


class Plan(BaseModel):
    id: str = "free"
    name: str = "Free"
    ai_limits: dict[str, int] = Field(default_factory=dict)  # empty = unlimited


class Account(BaseModel):
    profile: Profile
    plan: Plan
    ai_calls_today: int


class UpdateProfileRequest(BaseModel):
    placement: Placement | None = None  # also sets the level and finishes onboarding
    interests: Interests | None = None
