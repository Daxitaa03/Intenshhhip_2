from typing import Any, Dict

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .websocket import handle_session
from .models import ClientMessage
from .llm import run_tool_calling_chat

app = FastAPI(title="Realtime AI Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.post("/chat/tools")
async def chat_with_tools(payload: ClientMessage) -> JSONResponse:
    """
    HTTP endpoint that demonstrates LLM tool-calling.
    This is non-streaming and returns a single assistant message.
    """
    content = await run_tool_calling_chat(payload)
    return JSONResponse({"content": content})


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    try:
        await handle_session(websocket)
    except WebSocketDisconnect:
        # Client disconnected; nothing special to do for now
        pass


