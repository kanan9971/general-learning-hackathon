"""Supabase client factories. Service-role client is for cron/ingest ONLY (bypasses RLS)."""
from supabase import Client, create_client

from ..config import get_settings
from ..errors import ApiError


def service_client() -> Client:
    s = get_settings()
    return create_client(s.supabase_url, s.supabase_service_role_key)


def user_client(access_token: str) -> Client:
    """Client scoped to the caller's JWT so RLS enforces ownership on user tables."""
    s = get_settings()
    client = create_client(s.supabase_url, s.supabase_anon_key)
    client.postgrest.auth(access_token)
    return client


def require_local(e: Exception) -> None:
    """Call first in a store's `except`. Local dev may carry on with the in-memory twin; a signed-in learner
    gets a retryable error, because work kept in serverless memory looks saved and then disappears."""
    if isinstance(e, ApiError):
        raise e
    if not get_settings().allow_tokenless:
        raise ApiError("storage_unavailable", "We couldn't reach your saved progress. Please try again.", 503, True) from e
