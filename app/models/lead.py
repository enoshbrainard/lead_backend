from pydantic import BaseModel, EmailStr, Field
from datetime import datetime
from typing import List, Optional
from enum import Enum

class LeadStatus(str, Enum):
    NEW = "new"
    CONTACTED = "contacted"
    QUALIFIED = "qualified"
    LOST = "lost"
    WON = "won"

class Note(BaseModel):
    id: str
    content: str
    created_by_id: str
    created_by_name: str
    created_at: datetime

class ActivityLog(BaseModel):
    id: str
    action: str  # created, status_changed, assigned, note_added, deleted
    details: str
    performed_by_id: Optional[str] = None
    performed_by_name: Optional[str] = None
    created_at: datetime

class LeadCreate(BaseModel):
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    phone: Optional[str] = None
    company: Optional[str] = None
    estimated_value: Optional[float] = Field(0.0, ge=0.0)
    initial_note: Optional[str] = None
    follow_up_date: Optional[datetime] = None
    status: Optional[LeadStatus] = None
    assigned_to: Optional[str] = None

class LeadUpdate(BaseModel):
    status: Optional[LeadStatus] = None
    assigned_to: Optional[str] = None  # User ID, or "unassigned" to unassign
    follow_up_date: Optional[datetime] = None

class LeadResponse(BaseModel):
    id: str
    first_name: str
    last_name: str
    email: EmailStr
    phone: Optional[str] = None
    company: Optional[str] = None
    status: LeadStatus
    estimated_value: float
    assigned_to: Optional[str] = None
    assigned_to_name: Optional[str] = None
    notes: List[Note] = []
    activity_trail: List[ActivityLog] = []
    created_at: datetime
    updated_at: datetime
    follow_up_date: Optional[datetime] = None

class LeadListResponse(BaseModel):
    items: List[LeadResponse]
    total: int
    page: int
    pages: int
    size: int

class RepPerformance(BaseModel):
    user_id: Optional[str] = None
    username: str
    won_count: int
    pipeline_value: float

class AuditLogItem(BaseModel):
    lead_id: str
    lead_name: str
    action: str
    details: str
    performed_by_name: Optional[str] = None
    created_at: datetime

class AnalyticsResponse(BaseModel):
    total: int
    won: int
    conversion_rate: float
    pipeline_value: float
    status_distribution: dict
    leaderboard: List[RepPerformance]
    audit_logs: List[AuditLogItem]
