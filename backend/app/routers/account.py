"""The signed-in learner's profile, plan and usage."""
from fastapi import APIRouter

from ..deps import BearerToken, CurrentUser
from ..schemas.account import Account, UpdateProfileRequest
from ..services import account as account_service

router = APIRouter(prefix="/v1/account", tags=["account"])


@router.get("", response_model=Account)
def get_account(user_id: CurrentUser, token: BearerToken) -> Account:
    return account_service.get_account(user_id, token)


@router.put("/profile", response_model=Account)
def update_profile(req: UpdateProfileRequest, user_id: CurrentUser, token: BearerToken) -> Account:
    """Partial update: send only what changed."""
    return account_service.update_profile(user_id, token, req)
