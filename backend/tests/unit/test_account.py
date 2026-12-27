"""Accounts: profile sync, plan defaults, and never pretending a signed-in learner's work was saved."""
import jwt
import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.db import client as db_client
from app.db.memory_quiz import STORE
from app.errors import ApiError
from app.main import create_app
from app.services import account as account_service
from app.services import daily as daily_service
from app.services import quiz as quiz_service

PLACEMENT = {"level": "intermediate", "focus_concept_ids": ["duration"], "percent": 60, "answered_at": "2026-12-27T00:00:00Z"}


@pytest.fixture
def client(monkeypatch):
    st = Settings(data_mode="demo", auth_dev_bypass=True, quiz_use_memory=True, supabase_jwt_secret="s" * 32, vercel="")
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: st
    for mod in (account_service, quiz_service):
        monkeypatch.setattr(mod, "get_settings", lambda: st)
    STORE.reset()
    yield TestClient(app)
    STORE.reset()


def test_a_new_learner_is_on_the_free_unlimited_plan_and_not_onboarded(client):
    a = client.get("/v1/account").json()
    assert a["plan"] == {"id": "free", "name": "Free", "ai_limits": {}}
    assert a["profile"] == {"level": "beginner", "onboarded": False, "placement": None, "interests": None}


def test_placement_and_interests_are_saved_independently(client):
    a = client.put("/v1/account/profile", json={"placement": PLACEMENT}).json()
    assert a["profile"]["onboarded"] and a["profile"]["level"] == "intermediate"
    assert quiz_service.current_level("00000000-0000-0000-0000-000000000000", None) == "intermediate"
    a = client.put("/v1/account/profile", json={"interests": {"sections": ["fx"], "watch": ["TSLA"]}}).json()
    assert a["profile"]["interests"]["watch"] == ["TSLA"] and a["profile"]["placement"] == PLACEMENT


def test_a_learner_cannot_send_themselves_a_plan(client):
    a = client.put("/v1/account/profile", json={"plan": {"id": "pro"}, "placement": PLACEMENT}).json()
    assert a["plan"]["id"] == "free"


def test_anonymous_supabase_tokens_are_rejected(client):
    tok = jwt.encode({"sub": "u", "aud": "authenticated", "is_anonymous": True}, "s" * 32, algorithm="HS256")
    assert client.get("/v1/account", headers={"Authorization": f"Bearer {tok}"}).status_code == 401


@pytest.fixture
def signed_in_with_db_down(monkeypatch):
    st = Settings(auth_dev_bypass=False, quiz_use_memory=False, supabase_url="https://x.supabase.co", supabase_anon_key="k")

    def down(_token):
        raise ConnectionError("db down")
    for mod in (account_service, daily_service, quiz_service):
        monkeypatch.setattr(mod, "get_settings", lambda: st)
    monkeypatch.setattr(db_client, "get_settings", lambda: st)

    class Broken:
        def __getattr__(self, _):
            down(None)
    for mod in (account_service, daily_service, quiz_service):
        monkeypatch.setattr(mod, "user_client", lambda _t: Broken())
    STORE.reset()
    yield
    STORE.reset()


def test_a_failed_save_is_reported_not_kept_in_memory(signed_in_with_db_down):
    calls = [
        lambda: account_service.get_account("u", "tok"),
        lambda: daily_service._load_cycle("u", "tok"),
        lambda: daily_service._save_session("u", "tok", {"session_date": "2026-12-24"}),
        lambda: quiz_service.set_level("u", "tok", "advanced"),
        lambda: quiz_service._insert_attempt("u", "tok", quiz_service.get_settings(), {"id": "a"}),
    ]
    for call in calls:
        with pytest.raises(ApiError) as e:
            call()
        assert e.value.code == "storage_unavailable" and e.value.retryable


def test_local_development_still_falls_back_to_memory(monkeypatch):
    monkeypatch.setattr(db_client, "get_settings", lambda: Settings(auth_dev_bypass=True, vercel=""))
    db_client.require_local(ConnectionError("down"))  # no raise
