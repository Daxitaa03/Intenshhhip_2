import os
from typing import Any, Dict, Optional

from supabase import create_client, Client


_supabase_client: Optional[Client] = None


def get_supabase() -> Client:
    """
    Lazily construct and cache the Supabase client.
    """
    global _supabase_client
    if _supabase_client is not None:
        return _supabase_client

    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_ANON_KEY")

    if not url or not key:
        raise RuntimeError("Supabase env vars not configured")

    _supabase_client = create_client(url, key)
    return _supabase_client


def create_session(user_id: Optional[str] = None) -> str:
    """
    Create a new session row and return its id.
    """
    client = get_supabase()
    result = client.table("sessions").insert({"user_id": user_id}).select("id").execute()
    # supabase-py returns data as list of dicts
    session_id = result.data[0]["id"]
    return str(session_id)


def insert_row(table: str, payload: Dict[str, Any]) -> None:
    """
    Simple helper to insert a row into any table.
    This is sync for simplicity; for heavy workloads you may want async.
    """
    client = get_supabase()
    client.table(table).insert(payload).execute()


def insert_event(session_id: str, role: str, content: str, metadata: Optional[Dict[str, Any]] = None) -> None:
    """
    Log a chat event (user / assistant / system) to the events table.
    """
    insert_row(
        "events",
        {
            "session_id": session_id,
            "role": role,
            "content": content,
            "metadata": metadata or {},
        },
    )

