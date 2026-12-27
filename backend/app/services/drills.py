"""Timed maths drills. The drill id is a signed ticket holding the seed and start time, so nothing is stored until
the learner finishes and the client never holds the answers."""
import base64
import hashlib
import hmac
import json
import secrets
import time
from datetime import datetime, timezone

from ..config import get_settings
from ..db import drills as drills_db
from ..db.client import require_local, user_client
from ..db.memory_quiz import STORE, deep
from ..errors import ApiError
from ..learning import drills as gen
from ..schemas.drills import (
    Drill, DrillItem, DrillPrompt, DrillResult, DrillRun, DrillSummary, DrillTopicOption, FinishDrillRequest,
    StartDrillRequest, TopicScore,
)

LIMIT = {"sprint": gen.SPRINT_SECONDS, "test": gen.TEST_SECONDS}
GRACE_SECONDS = 30  # countdown before the first question, plus a slow connection
HISTORY = 30


def _now() -> float:
    return time.time()


def _db(token: str | None):
    s = get_settings()
    if s.quiz_use_memory or not token or not s.supabase_url or not s.supabase_anon_key:
        return None
    return user_client(token)


# ---------- signed ticket ----------

def _sign(body: str) -> str:
    return hmac.new(get_settings().quiz_hmac_secret.encode(), f"drill:{body}".encode(), hashlib.sha256).hexdigest()


def _issue(payload: dict) -> str:
    body = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
    return f"{body}.{_sign(body)}"


def _open(ticket: str, user_id: str) -> dict:
    body, _, sig = ticket.partition(".")
    expired = ApiError("drill_expired", "This drill can't be marked any more. Start a new one.", 409)
    if not hmac.compare_digest(sig.encode(), _sign(body).encode()):
        raise expired
    payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    if payload["user"] != user_id or payload["v"] != gen.VERSION:
        raise expired
    return payload


# ---------- use cases ----------

def start(user_id: str, req: StartDrillRequest) -> Drill:
    payload = {"v": gen.VERSION, "user": user_id, "seed": secrets.randbits(48), "mode": req.mode, "level": req.level,
               "topics": list(dict.fromkeys(req.topics)), "at": int(_now())}
    qs = gen.build(payload["seed"], req.mode, payload["topics"], req.level)
    return Drill(drill_id=_issue(payload), mode=req.mode, seconds=LIMIT[req.mode],
                 questions=[DrillPrompt(topic=q.topic, prompt=q.prompt, unit=q.unit) for q in qs])  # type: ignore[arg-type]


def finish(user_id: str, token: str | None, req: FinishDrillRequest) -> DrillResult:
    p = _open(req.drill_id, user_id)
    qs = gen.build(p["seed"], p["mode"], p["topics"], p["level"])
    limit, elapsed = LIMIT[p["mode"]], _now() - p["at"]
    items: list[DrillItem] = []
    topics: dict[str, list[int]] = {}
    for q, given in zip(qs, req.answers):
        ok = gen.is_correct(q, given)
        items.append(DrillItem(prompt=q.prompt, unit=q.unit, given=given, answer=q.answer, solution=q.solution,
                               verdict="correct" if ok else "skipped" if given is None else "wrong"))
        t = topics.setdefault(q.topic, [0, 0])
        t[0] += ok
        t[1] += 1
    correct = sum(i.verdict == "correct" for i in items)
    answered = sum(i.given is not None for i in items)
    seconds = max(1, min(limit, round(elapsed)))
    counted = False
    previous = None
    if items and elapsed <= limit + GRACE_SECONDS:
        previous = _best(user_id, token, p["mode"])
        counted = _save(user_id, token, {
            "user_id": user_id, "drill_key": f"{p['seed']}-{p['at']}", "mode": p["mode"], "level": p["level"],
            "correct": correct, "answered": answered, "seen": len(items), "seconds": seconds,
            "by_topic": topics, "finished_at": datetime.now(timezone.utc).isoformat()})
    return DrillResult(mode=p["mode"], correct=correct, answered=answered, seen=len(items), seconds=seconds,
                       counted=counted, is_best=counted and correct > (previous or 0),
                       by_topic=_scores(topics), items=items)


def summary(user_id: str, token: str | None) -> DrillSummary:
    runs = _runs(user_id, token)
    totals: dict[str, list[int]] = {}
    for run in runs:
        for t, (c, n) in run["by_topic"].items():
            cur = totals.setdefault(t, [0, 0])
            cur[0] += c
            cur[1] += n
    return DrillSummary(
        topics=[DrillTopicOption(id=t, title=title) for t, title in gen.TOPIC_TITLES.items()],  # type: ignore[arg-type]
        best={m: _best(user_id, token, m) for m in LIMIT},  # type: ignore[misc]
        recent=[DrillRun(**{k: r[k] for k in DrillRun.model_fields if k != "finished_at"}, finished_at=str(r["finished_at"]))
                for r in runs[:10]],
        by_topic=sorted(_scores(totals), key=lambda t: t.correct / t.seen))


def finished_since(user_id: str, token: str | None, since: str) -> dict | None:
    """The latest counted sprint with at least one answer after `since` (for the interview day)."""
    t0 = datetime.fromisoformat(since)
    return next((r for r in _runs(user_id, token) if r["mode"] == "sprint" and r["answered"]
                 and datetime.fromisoformat(str(r["finished_at"])) >= t0), None)


def _scores(topics: dict[str, list[int]]) -> list[TopicScore]:
    return [TopicScore(topic=t, title=gen.TOPIC_TITLES[t], correct=c, seen=n)  # type: ignore[arg-type]
            for t, (c, n) in topics.items() if t in gen.TOPIC_TITLES and n]


# ---------- persistence ----------

def _save(user_id: str, token: str | None, row: dict) -> bool:
    db = _db(token)
    if db is not None:
        try:
            return drills_db.insert_run(db, row)
        except Exception as e:  # noqa: BLE001
            require_local(e)
    rows = STORE.drill_runs.setdefault(user_id, [])
    if any(r["drill_key"] == row["drill_key"] for r in rows):
        return False
    rows.insert(0, deep(row))
    return True


def _runs(user_id: str, token: str | None) -> list[dict]:
    db = _db(token)
    if db is not None:
        try:
            return drills_db.list_runs(db, user_id, HISTORY)
        except Exception as e:  # noqa: BLE001
            require_local(e)
    return deep(STORE.drill_runs.get(user_id, []))[:HISTORY]


def _best(user_id: str, token: str | None, mode: str) -> int | None:
    db = _db(token)
    if db is not None:
        try:
            return drills_db.best(db, user_id, mode)
        except Exception as e:  # noqa: BLE001
            require_local(e)
    return max((r["correct"] for r in STORE.drill_runs.get(user_id, []) if r["mode"] == mode), default=None)
