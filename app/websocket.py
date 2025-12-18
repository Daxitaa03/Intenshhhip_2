from typing import Any, Dict, Optional

from fastapi import WebSocket

from .db import create_session, insert_event
from .llm import stream_llm_response
from .models import ClientMessage, ServerEvent
from .tasks import enqueue_session_summary


async def handle_session(websocket: WebSocket) -> None:
    """
    Session handler:
    - Ensures a session id (creates one if the client did not send it)
    - Receives JSON messages from the client and logs them to Supabase
    - Streams LLM tokens back as JSON events
    - Optionally enqueues a background summary when the client ends the session
    """
    session_id: Optional[str] = None

    while True:
        data = await websocket.receive_json()
        msg = ClientMessage(**data)

        # Ensure we have a session id for logging
        if msg.session_id:
            session_id = msg.session_id
        if session_id is None:
            session_id = create_session()

        # Echo the resolved session id back on the first message if the client didn't send one
        if not msg.session_id:
            await websocket.send_json(
                ServerEvent(
                    type="session_started",
                    data={"session_id": session_id},
                ).model_dump()
            )

        # Log the user message
        insert_event(session_id=session_id, role="user", content=msg.content, metadata=msg.metadata)

        # Stream assistant tokens and accumulate the full reply for logging
        assistant_text_parts: list[str] = []
        async for chunk in stream_llm_response(msg):
            assistant_text_parts.append(chunk)
            event = ServerEvent(type="token", data={"text": chunk})
            await websocket.send_json(event.model_dump())

        full_assistant_text = "".join(assistant_text_parts)
        insert_event(session_id=session_id, role="assistant", content=full_assistant_text)

        # Optionally, allow the client to signal the end of the session to trigger a summary
        if msg.metadata.get("end_session"):
            enqueue_session_summary(session_id, metadata={"trigger": "client_end_session"})


