"""User-JWT reads/writes for the learner profile, plan and usage (RLS: own rows; plans are read-only)."""
from __future__ import annotations

from supabase import Client

ENTITLED = ("active", "trialing", "past_due")  # past_due keeps access while the provider retries the card


def _first(res) -> dict | None:
    return (res.data or [None])[0]


def get_profile(db: Client, user_id: str) -> dict | None:
    return _first(db.table("profiles").select("*").eq("user_id", user_id).limit(1).execute())


def upsert_profile(db: Client, user_id: str, fields: dict) -> dict:
    return _first(db.table("profiles").upsert({**fields, "user_id": user_id}, on_conflict="user_id").execute()) or fields


def get_plan(db: Client, user_id: str) -> dict | None:
    """The plan on an entitled subscription, else the free plan."""
    sub = _first(db.table("subscriptions").select("plan_id,status").eq("user_id", user_id).limit(1).execute())
    plan_id = sub["plan_id"] if sub and sub["status"] in ENTITLED else "free"
    return _first(db.table("plans").select("id,name,ai_limits").eq("id", plan_id).limit(1).execute())


def ai_calls_since(db: Client, since: str) -> int:
    return int(db.rpc("my_ai_calls_since", {"since": since}).execute().data or 0)
