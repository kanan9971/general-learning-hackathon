"""One record per AI call, per learner (`llm_calls`). Paid plans will count these against `plans.ai_limits`;
nothing is limited today. Every service that calls the LLM must record here."""
from ..db import knowledge
from ..db.client import service_client
from ..llm.structured import LLMResult


def record(user_id: str, route: str, prompt_version: str, *, result: LLMResult | None = None,
           model: str = "", error: Exception | None = None) -> None:
    row = {"user_id": user_id, "route": route, "prompt_version": prompt_version, "ok": result is not None}
    if result is not None:
        row |= {"model": result.model, "latency_ms": result.latency_ms,
                "input_tokens": result.input_tokens, "output_tokens": result.output_tokens}
    else:
        row |= {"model": model, "error": str(error)[:300]}
    write(row)


def write(row: dict) -> None:
    try:
        knowledge.log_llm_call(service_client(), row)
    except Exception:  # noqa: BLE001 - Supabase not configured locally; a missing audit row never breaks a request
        pass
