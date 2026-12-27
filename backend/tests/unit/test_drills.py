"""Desk maths drill: the answer key must be right, reproducible, and never sent before the drill is finished."""
import re

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.learning import drills
from app.main import create_app


def _many(topic, level, n=300):
    import random
    r = random.Random(7)
    return [drills.GENERATORS[topic](r, level) for _ in range(n)]


def _nums(s):
    return [float(x.replace(",", "").replace("−", "-")) for x in re.findall(r"[−-]?\d[\d,]*(?:\.\d+)?", s)]


def test_a_drill_is_rebuilt_exactly_from_its_seed_without_repeats():
    a = drills.build(42, "sprint", ["fx", "dv01"], "advanced")
    assert a == drills.build(42, "sprint", ["fx", "dv01"], "advanced") and a != drills.build(43, "sprint", ["fx", "dv01"], "advanced")
    assert {q.topic for q in a} == {"fx", "dv01"} and len(a) == drills.SPRINT_QUESTIONS
    t = drills.build(1, "test", [], "beginner")
    assert len(t) == 80 and {q.topic for q in t} == {"arithmetic"} and len({q.prompt for q in t}) == 80


# Answers recomputed independently, from the words of the question alone.
def test_arithmetic_answers():
    for lv in range(3):
        for q in _many("arithmetic", lv):
            p = q.prompt.replace(" of ", " * ").replace("%", "/100").replace("×", "*").replace("÷", "/").replace("−", "-")
            assert eval(p) == pytest.approx(q.answer), q  # noqa: S307 - our own generated strings


def test_rates_answers():
    for lv in range(3):
        for q in _many("duration", lv):
            n = _nums(q.prompt)
            sign = 1 if "rise" in q.prompt else -1
            if "convexity" in q.prompt.lower():
                y = sign * n[2] / 1e4
                want = (-n[0] * y + n[1] * y * y / 2) * 100
            else:
                want = -sign * n[0] * n[1] / 100
            assert q.answer == pytest.approx(want, abs=1e-5), q
        for q in _many("dv01", lv):
            n = _nums(q.prompt.replace("DV01", ""))
            want = (n[0] * 1e6 * n[1] * 1e-4 if "at par" in q.prompt else n[0] / n[1] if "Contracts" in q.prompt
                    else n[0] * n[1] * (-1 if "rise" in q.prompt else 1))
            assert q.answer == pytest.approx(want), q
        for q in _many("carry", lv):
            n = _nums(q.prompt)
            want = n[1] * n[0] / 100 if "slopes" in q.prompt else n[0] * 1e6 * (n[1] - n[2]) / 100 * n[3] / 360
            assert q.answer == pytest.approx(want, abs=1e-3), q


def test_fx_option_and_percent_answers():
    for lv in range(3):
        for q in _many("fx", lv):
            n = _nums(q.prompt)
            if "EUR/JPY" in q.prompt:
                want = n[0] * n[1]
            elif "pips" in q.prompt:
                want = n[0] * 1e6 * n[1] * 1e-4 * (1 if "rises" in q.prompt else -1)
            else:
                want = n[0] * (n[2] - n[3]) / 100 * abs(n[1]) / 12 * 1e4
            assert q.answer == pytest.approx(want, abs=1e-3), q
        for q in _many("options", lv):
            n = _nums(q.prompt.replace("-strike", ""))
            call = "call for" in q.prompt or "calls" in q.prompt
            if "expires" in q.prompt:
                want = max(n[2] - n[0], 0) - n[1] if call else max(n[0] - n[2], 0) - n[1]
            elif "Breakeven" in q.prompt:
                want = n[0] + n[1] if call else n[0] - n[1]
            elif "Zero rates" in q.prompt:
                want = n[2] + n[0] - n[1]
                assert want > 0, q
            else:
                want = n[0] * n[1] * n[2]
            assert q.answer == pytest.approx(want), q
        for q in _many("percent_bp", lv):
            n = _nums(q.prompt)
            want = (n[0] * n[1] * 100 / 1000 if "bp of" in q.prompt else (n[1] - n[0]) * 100 if "yield" in q.prompt
                    else (n[1] / n[0] - 1) * 100)
            assert q.answer == pytest.approx(want, abs=1e-6), q


def test_probability_answers_by_enumeration():
    from itertools import product
    for lv in range(3):
        for q in _many("probability", lv):
            n = _nums(q.prompt)
            if "trade" in q.prompt:
                want = n[0] * n[1] / 100 - n[2] * (100 - n[1]) / 100
            elif "above" in q.prompt:
                want = sum(x for x in range(1, 7) if x > n[0]) / 6
            elif "coin" in q.prompt:
                flips = list(product((0, 1), repeat=int(n[0])))
                want = 100 * sum(sum(f) == n[1] for f in flips) / len(flips)
            else:
                rolls = list(product(range(1, 7), repeat=int(n[0])))
                want = 100 * sum(6 in x for x in rolls) / len(rolls)
            assert q.answer == pytest.approx(want, abs=1e-5), q


def test_approximate_answers_get_leeway_and_exact_ones_do_not():
    q = next(q for q in _many("duration", 1) if abs(q.answer) > 1)
    assert drills.is_correct(q, q.answer * 1.015) and not drills.is_correct(q, q.answer * 1.03) and not drills.is_correct(q, -q.answer)
    q = _many("arithmetic", 0)[0]
    assert drills.is_correct(q, q.answer) and not drills.is_correct(q, q.answer + 1)
    assert not drills.is_correct(q, None) and not drills.is_correct(q, float("nan"))


# ---------- API ----------

@pytest.fixture
def client(monkeypatch):
    from app.db.memory_quiz import STORE
    from app.services import drills as service
    st = Settings(data_mode="demo", auth_dev_bypass=True, quiz_use_memory=True, vercel="")
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: st
    monkeypatch.setattr(service, "get_settings", lambda: st)
    STORE.reset()
    yield TestClient(app)
    STORE.reset()


def _start(client, **body):
    return client.post("/v1/drills", json={"mode": "sprint", "level": "beginner", **body}).json()


def _finish(client, drill, answers):
    return client.post("/v1/drills/finish", json={"drill_id": drill["drill_id"], "answers": answers})


def _key(drill):
    from app.services import drills as service
    p = service._open(drill["drill_id"], "00000000-0000-0000-0000-000000000000")
    return [q.answer for q in drills.build(p["seed"], p["mode"], p["topics"], p["level"])]


def test_the_answers_are_not_sent_until_the_drill_is_finished(client):
    d = _start(client, topics=["dv01"])
    assert d["seconds"] == 120 and len(d["questions"]) == 60 and set(d["questions"][0]) == {"topic", "prompt", "unit"}
    key = _key(d)
    res = _finish(client, d, [key[0], None, key[2] + 999]).json()
    assert (res["correct"], res["answered"], res["seen"]) == (1, 2, 3)
    assert [i["verdict"] for i in res["items"]] == ["correct", "skipped", "wrong"] and all(i["solution"] for i in res["items"])
    assert res["by_topic"] == [{"topic": "dv01", "title": "DV01 and hedging", "correct": 1, "seen": 3}]


def test_results_are_saved_once_and_build_a_best_score(client):
    d = _start(client)
    key = _key(d)
    assert _finish(client, d, key[:5]).json()["is_best"]
    assert _finish(client, d, key[:9]).json()["counted"] is False  # the same drill cannot be handed in twice
    e = _start(client)
    assert not _finish(client, e, _key(e)[:2]).json()["is_best"]
    s = client.get("/v1/drills").json()
    assert s["best"]["sprint"] == 5 and s["best"]["test"] is None and len(s["recent"]) == 2
    assert sum(t["seen"] for t in s["by_topic"]) == 7


def test_a_late_drill_is_marked_but_does_not_count(client, monkeypatch):
    from app.services import drills as service
    d = _start(client)
    key = _key(d)
    real = service._now()
    monkeypatch.setattr(service, "_now", lambda: real + 400)
    res = _finish(client, d, key[:5]).json()
    assert res["correct"] == 5 and res["counted"] is False
    assert client.get("/v1/drills").json()["best"]["sprint"] is None


def test_tampered_or_foreign_drills_are_refused(client):
    d = _start(client)
    assert _finish(client, {"drill_id": d["drill_id"][:-3] + "abc"}, []).json()["code"] == "drill_expired"
    assert _finish(client, {"drill_id": "nonsense"}, []).status_code == 409
    from app.errors import ApiError
    from app.services import drills as service
    with pytest.raises(ApiError):
        service._open(d["drill_id"], "someone-else")
    assert client.post("/v1/drills", json={"mode": "sprint", "topics": ["astrology"]}).status_code == 422
