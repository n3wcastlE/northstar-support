from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

Category = Literal['boards', 'shelving', 'returns', 'shipping', 'other']


class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Incoming(StrictModel):
    message_id: str = Field(min_length=1, max_length=160)
    thread_id: str = Field(min_length=1, max_length=160)
    sender: str = Field(default='customer@example.com', min_length=3, max_length=200)
    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=8000)
    has_attachments: bool = False
    automatic: bool = False


class Classification(StrictModel):
    category: Category
    language: str = Field(max_length=60)
    needs_human: bool
    reason: str = Field(max_length=500)
    issue: Literal['none', 'missing-part', 'leak', 'damage', 'wrong-item', 'refund', 'tracking', 'safety']
    order_id: str = Field(default='', max_length=100)
    troubleshooting_done: bool = False


class Draft(StrictModel):
    reply: str = Field(min_length=1, max_length=3000, description='Only the customer-facing email body. Never include field names, boolean flags, document IDs or internal diagnostics in this text.')
    enough_information: bool
    promises_action: bool
    source_ids: list[str] = Field(max_length=8)


class Decision(StrictModel):
    action: Literal['draft', 'escalate', 'skip']
    category: Category = 'other'
    reply: str = ''
    reason: str
    proposed_action: str | None = None
    sources: list[dict] = Field(default_factory=list)
    trace: list[dict] = Field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    model: str = ''
