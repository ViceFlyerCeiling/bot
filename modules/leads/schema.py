"""Pydantic-модели данных для заявок."""

import time
from typing import Optional

from pydantic import BaseModel, Field


class LeadData(BaseModel):
    user_id: int
    username: Optional[str] = None
    name: str
    phone: str
    service: Optional[str] = None
    comment: Optional[str] = None
    source: str = "bot"
    created_at: int = Field(default_factory=lambda: int(time.time()))
