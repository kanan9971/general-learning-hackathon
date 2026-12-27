"""Learner profile, plan and AI usage. Level still lives in quiz preferences too (the paper book and quiz read
it there), so saving a placement updates both."""
from datetime import datetime, time, timezone

from ..config import get_settings
from ..db import account as account_db
from ..db.client import require_local, user_client
from ..db.memory_quiz import STORE, deep
from ..schemas.account import Account, Plan, Profile, UpdateProfileRequest
from . import quiz as quiz_service


def _db(token: str | None):
    s = get_settings()
    if s.quiz_use_memory or not token or not s.supabase_url or not s.supabase_anon_key:
        return None
    return user_client(token)


def _profile(row: dict | None) -> Profile:
    if not row:
        return Profile()
    return Profile(level=row.get("level") or "beginner", onboarded=bool(row.get("onboarded_at")),
                   placement=row.get("placement"), interests=row.get("interests"))


def get_account(user_id: str, token: str | None) -> Account:
    db = _db(token)
    if db is not None:
        try:
            midnight = datetime.combine(datetime.now(timezone.utc).date(), time(), timezone.utc)
            return Account(profile=_profile(account_db.get_profile(db, user_id)),
                           plan=Plan.model_validate(account_db.get_plan(db, user_id) or {}),
                           ai_calls_today=account_db.ai_calls_since(db, midnight.isoformat()))
        except Exception as e:  # noqa: BLE001
            require_local(e)
    return Account(profile=_profile(deep(STORE.profiles.get(user_id))), plan=Plan(), ai_calls_today=0)


def update_profile(user_id: str, token: str | None, req: UpdateProfileRequest) -> Account:
    now = datetime.now(timezone.utc).isoformat()
    fields: dict = {"updated_at": now}
    if req.placement:
        fields |= {"placement": req.placement.model_dump(), "level": req.placement.level, "onboarded_at": now}
    if req.interests:
        fields["interests"] = req.interests.model_dump()
    db = _db(token)
    try:
        if db is None:
            STORE.profiles[user_id] = {**STORE.profiles.get(user_id, {}), **fields}
        else:
            account_db.upsert_profile(db, user_id, fields)
    except Exception as e:  # noqa: BLE001
        require_local(e)
        STORE.profiles[user_id] = {**STORE.profiles.get(user_id, {}), **fields}
    if req.placement:
        quiz_service.set_level(user_id, token, req.placement.level)
    return get_account(user_id, token)
