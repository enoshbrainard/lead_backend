from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional

class TemplateCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=100)
    subject: str = Field(..., min_length=1, max_length=200)
    body: str = Field(..., min_length=1)

class TemplateUpdate(BaseModel):
    title: Optional[str] = None
    subject: Optional[str] = None
    body: Optional[str] = None

class TemplateResponse(BaseModel):
    id: str
    title: str
    subject: str
    body: str
    created_by_id: str
    created_by_name: str
    created_at: datetime
    updated_at: datetime
