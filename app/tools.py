from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Awaitable, Callable, Dict, Protocol


class ToolFunc(Protocol):
    def __call__(self, **kwargs: Any) -> Awaitable[str] | str: ...


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: Dict[str, Any]
    handler: ToolFunc


def _get_server_time() -> str:
    """Return the current UTC time as an ISO 8601 string."""
    return datetime.utcnow().isoformat() + "Z"


TOOLS: Dict[str, Tool] = {
    "get_server_time": Tool(
        name="get_server_time",
        description="Get the current server time in UTC.",
        parameters={
            "type": "object",
            "properties": {},
            "required": [],
        },
        handler=_get_server_time,
    ),
}


def tool_schemas_for_openai() -> list[Dict[str, Any]]:
    """
    Convert internal Tool objects into the JSON schema expected
    by OpenAI / OpenAI-compatible tool calling.
    """
    return [
        {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters,
            },
        }
        for tool in TOOLS.values()
    ]


async def call_tool(name: str, arguments: Dict[str, Any]) -> str:
    """
    Resolve and execute a tool by name with the given JSON arguments.
    Returns a string payload suitable for feeding back to the LLM.
    """
    tool = TOOLS.get(name)
    if not tool:
        return f"Unknown tool '{name}'"

    result = tool.handler(**arguments)
    if isinstance(result, str):
        return result
    # Await async handlers transparently
    return await result


