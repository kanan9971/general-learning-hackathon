"""User-JWT data access for mock pitches (RLS: own rows only)."""
from __future__ import annotations

from supabase import Client


def insert(db: Client, row: dict) -> None:
    db.table("pitches").insert(row).execute()


def update(db: Client, user_id: str, pitch_id: str, fields: dict) -> None:
    db.table("pitches").update(fields).eq("id", pitch_id).eq("user_id", user_id).execute()


def get(db: Client, user_id: str, pitch_id: str) -> dict | None:
    rows = db.table("pitches").select("*").eq("id", pitch_id).eq("user_id", user_id).limit(1).execute().data
    return rows[0] if rows else None


def recent(db: Client, user_id: str, limit: int) -> list[dict]:
    return (db.table("pitches").select("id,status,structure,score,created_at,completed_at").eq("user_id", user_id)
            .order("created_at", desc=True).limit(limit).execute().data or [])
