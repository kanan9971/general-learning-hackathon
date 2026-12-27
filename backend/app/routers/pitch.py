"""Mock trade pitch: 90 seconds, three pushbacks, one scorecard."""
from uuid import UUID

from fastapi import APIRouter

from ..deps import BearerToken, CurrentUser
from ..schemas.pitch import Pitch, PitchSetup, ReplyRequest, StartPitchRequest
from ..services import pitch as pitch_service

router = APIRouter(prefix="/v1/pitches", tags=["pitch"])


@router.get("", response_model=PitchSetup)
async def setup(user_id: CurrentUser, token: BearerToken) -> PitchSetup:
    """Today's levels and headlines to pitch from, plus your recent pitches."""
    return await pitch_service.setup(user_id, token)


@router.post("", response_model=Pitch)
async def start(req: StartPitchRequest, user_id: CurrentUser, token: BearerToken) -> Pitch:
    return await pitch_service.start(user_id, token, req)


@router.get("/{pitch_id}", response_model=Pitch)
async def get(pitch_id: UUID, user_id: CurrentUser, token: BearerToken) -> Pitch:
    return await pitch_service.get(user_id, token, str(pitch_id))


@router.post("/{pitch_id}/reply", response_model=Pitch)
async def reply(pitch_id: UUID, req: ReplyRequest, user_id: CurrentUser, token: BearerToken) -> Pitch:
    return await pitch_service.reply(user_id, token, str(pitch_id), req)


@router.post("/{pitch_id}/resume", response_model=Pitch)
async def resume(pitch_id: UUID, user_id: CurrentUser, token: BearerToken) -> Pitch:
    return await pitch_service.resume(user_id, token, str(pitch_id))
