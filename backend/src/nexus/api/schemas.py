from __future__ import annotations

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(max_length=4000)
    connection_id: str = "demo"
    conversation_id: str | None = None
    idempotency_key: str | None = None


class AskResponse(BaseModel):
    run_id: str
    status: str


class ClarifyRequest(BaseModel):
    answers: dict[str, str] = {}


class ApprovalDecision(BaseModel):
    approve: bool
    comment: str = Field(default="", max_length=2000)
