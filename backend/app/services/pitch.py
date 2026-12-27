"""Mock pitch interview. Every answer is saved before the AI is called (rule 7), so a failed call never loses work:
a missing question falls back to a stock pushback, and a missing score can be requested again."""
import asyncio
import uuid
from datetime import datetime, timezone

from ..config import get_settings
from ..db import pitch as pitch_db
from ..db.client import require_local, user_client
from ..db.memory_quiz import STORE, deep
from ..errors import ApiError
from ..learning import pitch as rules
from ..llm.client import LLMError
from ..llm.prompts import pitch_interviewer as prompt
from ..llm.structured import generate
from ..rag.context import build_news_context
from ..schemas.ai import PitchQuestionLLM, PitchScoreLLM
from ..schemas.markets import Headline, MarketsFeed, Move
from ..schemas.pitch import (
    CRITERIA, CriterionScore, LevelCheck, Pitch, PitchScorecard, PitchSetup, PitchSummary, ReplyRequest,
    StartPitchRequest,
)
from ..trading_calendar import last_trading_day, study_day
from . import ai_usage
from . import markets as markets_service

RECENT = 10


async def _feed(user_id: str, watch: list[str]) -> MarketsFeed:
    session = last_trading_day(study_day(datetime.now(timezone.utc)))
    return await markets_service.build_feed(user_id, [], watch, session=session)


def _moves(feed: MarketsFeed) -> dict[str, Move]:
    return {m.symbol: m for s in feed.sections if s.id != "portfolio" for m in s.moves}


def _headlines(feed: MarketsFeed, section: str | None) -> list[Headline]:
    out: dict[str, Headline] = {}
    for sid in filter(None, (section, "macro")):
        sec = next((s for s in feed.sections if s.id == sid), None)
        for h in (sec.headlines[:4] if sec else []):
            out.setdefault(h.id, h)
    return list(out.values())[:6]


# ---------- use cases ----------

async def setup(user_id: str, token: str | None) -> PitchSetup:
    feed = await _feed(user_id, [])
    return PitchSetup(
        seconds=rules.PITCH_SECONDS, reply_seconds=rules.REPLY_SECONDS, instruments=list(_moves(feed).values()),
        headlines=_headlines(feed, None), as_of=feed.as_of, data_mode=feed.data_mode,
        recent=[PitchSummary(id=r["id"], status=r["status"], kind=r["structure"]["kind"],
                             instrument=r["structure"]["instrument"], score=r.get("score"), created_at=str(r["created_at"]))
                for r in _recent(user_id, token)])


async def start(user_id: str, token: str | None, req: StartPitchRequest) -> Pitch:
    s = req.structure
    check = rules.check_levels(s)
    if not check.ok:
        raise ApiError("levels_inconsistent", check.problem or "Check your levels", 422)
    feed = await _feed(user_id, [s.symbol] if s.symbol else [])
    moves = _moves(feed)
    target = moves.get(s.symbol or "")
    facts = ([target] if target else []) + [m for m in feed.top_moves if m is not target][:5]
    row = {"id": str(uuid.uuid4()), "user_id": user_id, "level": req.level, "status": "questioning",
           "structure": s.model_dump(), "pitch": req.pitch.strip(), "turns": [], "level_check": check.model_dump(),
           # frozen, so every question and the score are judged against the same market
           "evidence": {"facts": [markets_service._fact_row(m) for m in facts],
                        "headlines": [h.model_dump() for h in _headlines(feed, target.section if target else None)]},
           "scorecard": None, "score": None, "created_at": datetime.now(timezone.utc).isoformat(), "completed_at": None}
    _insert(user_id, token, row)
    return await _ask(user_id, token, row)


async def reply(user_id: str, token: str | None, pitch_id: str, req: ReplyRequest) -> Pitch:
    row = _require(user_id, token, pitch_id)
    turns = row["turns"]
    if req.turn < len(turns) and turns[req.turn].get("reply"):  # a retried request: carry on from where we are
        return await _continue(user_id, token, row)
    if req.turn != len(turns) - 1:
        raise ApiError("wrong_turn", "That question isn't open. Reload the pitch.", 409, True)
    turns[req.turn]["reply"] = req.reply.strip()
    fields: dict = {"turns": turns}
    if len(turns) >= rules.TURNS:
        fields |= {"status": "awaiting_score", "completed_at": datetime.now(timezone.utc).isoformat()}
    _update(user_id, token, row, fields)
    return await _continue(user_id, token, row)


async def get(user_id: str, token: str | None, pitch_id: str) -> Pitch:
    return _view(_require(user_id, token, pitch_id))


async def resume(user_id: str, token: str | None, pitch_id: str) -> Pitch:
    """Pick up after an interruption: asks the missing question or requests the missing score."""
    return await _continue(user_id, token, _require(user_id, token, pitch_id))


def completed_since(user_id: str, token: str | None, since: str) -> dict | None:
    """The latest pitch taken through all three questions after `since` (for the interview day)."""
    t0 = datetime.fromisoformat(since)
    return next((r for r in _recent(user_id, token)
                 if r.get("completed_at") and datetime.fromisoformat(str(r["completed_at"])) >= t0), None)


# ---------- interviewer ----------

async def _continue(user_id: str, token: str | None, row: dict) -> Pitch:
    if row["status"] == "awaiting_score":
        return await _score(user_id, token, row)
    if row["status"] == "questioning" and (not row["turns"] or row["turns"][-1].get("reply")):
        return await _ask(user_id, token, row)
    return _view(row)


def _context(row: dict) -> dict:
    news, _ = build_news_context([Headline.model_validate(h) for h in row["evidence"]["headlines"]])
    return {"structure": row["structure"], "check": row["level_check"], "facts": row["evidence"]["facts"],
            "news_context": news, "pitch": row["pitch"], "turns": row["turns"]}


async def _call(user_id: str, route: str, model_cls, system: str, user: str, max_tokens: int):
    s = get_settings()
    try:
        res = await asyncio.to_thread(generate, model_cls, system=system, user=user, model=s.xai_model_fast,
                                      prompt_version=prompt.PROMPT_VERSION, max_tokens=max_tokens)
    except LLMError as e:
        ai_usage.record(user_id, route, prompt.PROMPT_VERSION, model=s.xai_model_fast, error=e)
        raise
    ai_usage.record(user_id, route, prompt.PROMPT_VERSION, result=res)
    return res.value


async def _ask(user_id: str, token: str | None, row: dict) -> Pitch:
    angles = rules.next_angles([t["angle"] for t in row["turns"]], LevelCheck.model_validate(row["level_check"]))
    try:
        v = await _call(user_id, "pitch.question", PitchQuestionLLM, prompt.ASK_SYSTEM,
                        prompt.build_ask(angles=angles, **_context(row)), 300)
        angle = v.angle if v.angle in angles else angles[0]
        question = markets_service.strip_numbers(v.question)
    except LLMError:
        angle, question = angles[0], rules.FALLBACK_QUESTIONS[angles[0]]
    _update(user_id, token, row, {"turns": [*row["turns"], {"angle": angle, "question": question, "reply": None}]})
    return _view(row)


async def _score(user_id: str, token: str | None, row: dict) -> Pitch:
    try:
        v = await _call(user_id, "pitch.score", PitchScoreLLM, prompt.SCORE_SYSTEM, prompt.build_score(**_context(row)), 1200)
        by = {c.id: c for c in v.criteria}
        if set(by) != set(CRITERIA):
            raise LLMError("grader skipped a criterion")
    except LLMError:
        return _view(row)  # stays awaiting_score; nothing is invented, and the learner can ask again
    clean = markets_service.strip_numbers
    card = PitchScorecard(
        score=rules.overall({c: by[c].score for c in CRITERIA}),
        criteria=[CriterionScore(id=c, title=rules.TITLES[c], score=by[c].score, comment=clean(by[c].comment))  # type: ignore[arg-type]
                  for c in CRITERIA],
        strengths=[clean(x) for x in v.strengths], gaps=[clean(x) for x in v.gaps], drill_next=clean(v.drill_next))
    _update(user_id, token, row, {"status": "scored", "scorecard": card.model_dump(), "score": card.score})
    return _view(row)


def _view(row: dict) -> Pitch:
    return Pitch(id=row["id"], status=row["status"], structure=row["structure"], pitch=row["pitch"], turns=row["turns"],
                 total_turns=rules.TURNS, check=row["level_check"], scorecard=row.get("scorecard"),
                 created_at=str(row["created_at"]))


# ---------- persistence ----------

def _db(token: str | None):
    s = get_settings()
    if s.quiz_use_memory or not token or not s.supabase_url or not s.supabase_anon_key:
        return None
    return user_client(token)


def _insert(user_id: str, token: str | None, row: dict) -> None:
    db = _db(token)
    if db is not None:
        try:
            return pitch_db.insert(db, row)
        except Exception as e:  # noqa: BLE001
            require_local(e)
    STORE.pitches.setdefault(user_id, []).insert(0, deep(row))


def _update(user_id: str, token: str | None, row: dict, fields: dict) -> None:
    row.update(fields)
    db = _db(token)
    if db is not None:
        try:
            return pitch_db.update(db, user_id, row["id"], fields)
        except Exception as e:  # noqa: BLE001
            require_local(e)
    for r in STORE.pitches.get(user_id, []):
        if r["id"] == row["id"]:
            r.update(deep(fields))


def _require(user_id: str, token: str | None, pitch_id: str) -> dict:
    row = None
    db = _db(token)
    if db is not None:
        try:
            row = pitch_db.get(db, user_id, pitch_id)
        except Exception as e:  # noqa: BLE001
            require_local(e)
    else:
        row = deep(next((r for r in STORE.pitches.get(user_id, []) if r["id"] == pitch_id), None))
    if not row:
        raise ApiError("not_found", "Pitch not found", 404)
    return row


def _recent(user_id: str, token: str | None) -> list[dict]:
    db = _db(token)
    if db is not None:
        try:
            return pitch_db.recent(db, user_id, RECENT)
        except Exception as e:  # noqa: BLE001
            require_local(e)
    return deep(STORE.pitches.get(user_id, []))[:RECENT]
