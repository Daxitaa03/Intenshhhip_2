import os
import json
from typing import AsyncGenerator, Dict, Any, List

import httpx

from .models import ClientMessage
from .tools import tool_schemas_for_openai, call_tool

LLM_API_URL = os.getenv("LLM_API_URL", "https://api.openai.com/v1/chat/completions")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")


async def stream_llm_response(message: ClientMessage) -> AsyncGenerator[str, None]:
    """
    Streaming wrapper around an OpenAI-compatible chat completion API.
    Used by the WebSocket endpoint; does not perform tool-calling.
    """
    if not LLM_API_KEY:
        # Fallback: echo behavior for local testing without keys
        yield f"Echo: {message.content}"
        return

    headers = {
        "Authorization": f"Bearer {LLM_API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": LLM_MODEL,
        "stream": True,
        "messages": [
            {"role": "user", "content": message.content},
        ],
    }

    async with httpx.AsyncClient(timeout=60.0) as client:
        async with client.stream("POST", LLM_API_URL, json=payload, headers=headers) as r:
            async for line in r.aiter_lines():
                if not line:
                    continue
                if line.startswith("data: "):
                    line = line[len("data: ") :]
                if line == "[DONE]":
                    break

                try:
                    chunk = json.loads(line)
                except Exception:
                    continue

                delta = (
                    chunk.get("choices", [{}])[0]
                    .get("delta", {})
                    .get("content")
                )
                if delta:
                    yield delta


async def run_tool_calling_chat(message: ClientMessage) -> str:
    """
    Non-streaming helper that demonstrates OpenAI-style tool calling.
    This is used by the /chat/tools HTTP endpoint.
    """
    if not LLM_API_KEY:
        return f"(dev mode, no LLM_API_KEY set)\n\nYou asked: {message.content}"

    messages: List[Dict[str, Any]] = [
        {"role": "user", "content": message.content},
    ]

    tools = tool_schemas_for_openai()

    headers = {
        "Authorization": f"Bearer {LLM_API_KEY}",
        "Content-Type": "application/json",
    }

    async with httpx.AsyncClient(timeout=60.0) as client:
        # At most two tool-calling rounds for safety
        for _ in range(2):
            payload: Dict[str, Any] = {
                "model": LLM_MODEL,
                "stream": False,
                "messages": messages,
            }
            if tools:
                payload["tools"] = tools
                payload["tool_choice"] = "auto"

            resp = await client.post(LLM_API_URL, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()

            choice = data.get("choices", [{}])[0]
            msg = choice.get("message", {})
            tool_calls = msg.get("tool_calls") or []

            # If the model requested tools, execute them and loop again
            if tool_calls:
                messages.append(msg)
                for tool_call in tool_calls:
                    name = tool_call["function"]["name"]
                    raw_args = tool_call["function"].get("arguments") or "{}"
                    try:
                        args = json.loads(raw_args)
                    except Exception:
                        args = {}

                    tool_result = await call_tool(name, args)
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call["id"],
                            "name": name,
                            "content": tool_result,
                        }
                    )
                # Continue loop for a final answer
                continue

            # No tool calls: return the assistant content
            content = msg.get("content") or ""
            return content

    # Fallback in unlikely case no content is produced
    return "The model did not return any content."

