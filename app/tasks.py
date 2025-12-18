from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any, Dict, Optional, List

from .db import get_supabase, insert_row
from .llm import LLM_MODEL, LLM_API_KEY, LLM_API_URL
import httpx


async def _build_session_transcript(session_id: str) -> str:
    """
    Fetch all events for a session and build a plain-text transcript.
    """
    client = get_supabase()
    result = client.table("events").select("*").eq("session_id", session_id).order("created_at", desc=False).execute()
    rows: List[Dict[str, Any]] = result.data or []

    lines: List[str] = []
    for row in rows:
        role = row.get("role", "unknown")
        content = row.get("content", "")
        lines.append(f"{role.upper()}: {content}")
    return "\n".join(lines)


async def _generate_summary_with_llm(transcript: str) -> str:
    """
    Call the LLM once (non-streaming) to generate a concise session summary.
    """
    if not LLM_API_KEY:
        return "(dev mode) No LLM_API_KEY set; summary generation is disabled."

    headers = {
        "Authorization": f"Bearer {LLM_API_KEY}",
        "Content-Type": "application/json",
    }

    prompt = (
        "You are a helpful assistant tasked with summarizing a chat session.\n"
        "Produce a concise bullet-point summary of the key questions, answers, and follow-ups.\n\n"
        "Transcript:\n"
        f"{transcript}"
    )

    payload = {
        "model": LLM_MODEL,
        "stream": False,
        "messages": [
            {"role": "system", "content": "You are an expert summarization assistant."},
            {"role": "user", "content": prompt},
        ],
    }

    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(LLM_API_URL, json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()
        choice = data.get("choices", [{}])[0]
        message = choice.get("message", {})
        return message.get("content") or "No summary produced."


async def _session_summary_worker(session_id: str, metadata: Optional[Dict[str, Any]] = None) -> None:
    """
    Async worker that:
    - Reads the full session transcript from Supabase
    - Generates a short LLM summary
    - Stores the result in the session_jobs table
    """
    transcript = await _build_session_transcript(session_id)
    summary = await _generate_summary_with_llm(transcript)

    insert_row(
        "session_jobs",
        {
            "session_id": session_id,
            "job_type": "summary",
            "payload": {
                "summary": summary,
                "meta": metadata or {},
            },
            "created_at": datetime.utcnow().isoformat(),
        },
    )


def enqueue_session_summary(session_id: str, metadata: Optional[Dict[str, Any]] = None) -> None:
    """
    Fire-and-forget enqueue of the async summary worker on the current event loop.

    This is intentionally light-weight: for real production use, you might push
    into a durable queue (Celery, RQ, SQS, Supabase Edge functions, etc.).
    """
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        # Not running in an event loop (e.g. during testing); run synchronously.
        asyncio.run(_session_summary_worker(session_id, metadata))
        return

    loop.create_task(_session_summary_worker(session_id, metadata))



