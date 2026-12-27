"""Timed desk maths drills: a 2-minute sprint and an 80-in-8 test. No LLM."""
from fastapi import APIRouter

from ..deps import BearerToken, CurrentUser
from ..schemas.drills import Drill, DrillResult, DrillSummary, FinishDrillRequest, StartDrillRequest
from ..services import drills as drills_service

router = APIRouter(prefix="/v1/drills", tags=["drills"])


@router.get("", response_model=DrillSummary)
def summary(user_id: CurrentUser, token: BearerToken) -> DrillSummary:
    """Best scores, recent runs and accuracy by topic."""
    return drills_service.summary(user_id, token)


@router.post("", response_model=Drill)
def start(req: StartDrillRequest, user_id: CurrentUser) -> Drill:
    """The clock starts now. All questions come at once so no answer waits on the network."""
    return drills_service.start(user_id, req)


@router.post("/finish", response_model=DrillResult)
def finish(req: FinishDrillRequest, user_id: CurrentUser, token: BearerToken) -> DrillResult:
    return drills_service.finish(user_id, token, req)
