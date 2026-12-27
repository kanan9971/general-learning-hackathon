"""User-JWT data access for finished maths drills (RLS: own rows only)."""
from __future__ import annotations

from supabase import Client


def insert_run(db: Client, row: dict) -> bool:
    """False when this drill was already handed in."""
    res = db.table("drill_runs").upsert(row, on_conflict="user_id,drill_key", ignore_duplicates=True).execute()
    return bool(res.data)


def list_runs(db: Client, user_id: str, limit: int) -> list[dict]:
    return (db.table("drill_runs").select("*").eq("user_id", user_id)
            .order("finished_at", desc=True).limit(limit).execute().data or [])


def best(db: Client, user_id: str, mode: str) -> int | None:
    rows = (db.table("drill_runs").select("correct").eq("user_id", user_id).eq("mode", mode)
            .order("correct", desc=True).limit(1).execute().data or [])
    return rows[0]["correct"] if rows else None
