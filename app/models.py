from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


class ClientMessage(BaseModel):
    session_id: Optional[str] = Field(default=None, description="Client session id")
    content: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ServerEvent(BaseModel):
    type: str
    data: Dict[str, Any]
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class Session(BaseModel):
    id: str
    created_at: datetime
    user_id: Optional[str] = None


