import uuid
import logging
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from bson import ObjectId

from app.db import get_database
from app.auth import get_current_user, get_current_admin, get_current_user_optional
from app.models.user import UserRole
from app.models.lead import (
    LeadCreate, LeadResponse, LeadUpdate, LeadListResponse, Note, ActivityLog, LeadStatus, AnalyticsResponse
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/leads", tags=["leads"])

async def resolve_username(user_id_str: Optional[str], db) -> Optional[str]:
    if not user_id_str or user_id_str == "unassigned":
        return None
    try:
        user = await db["users"].find_one({"_id": ObjectId(user_id_str)})
        return user["username"] if user else "Unknown User"
    except Exception:
        return "Unknown User"

async def to_lead_response(lead_dict: dict, db) -> LeadResponse:
    lead_dict["id"] = str(lead_dict["_id"])
    
    # Resolve assigned to name
    assigned_to_id = lead_dict.get("assigned_to")
    assigned_to_name = None
    if assigned_to_id:
        assigned_to_name = await resolve_username(assigned_to_id, db)
        
    return LeadResponse(
        id=lead_dict["id"],
        first_name=lead_dict["first_name"],
        last_name=lead_dict["last_name"],
        email=lead_dict["email"],
        phone=lead_dict.get("phone"),
        company=lead_dict.get("company"),
        status=LeadStatus(lead_dict["status"]),
        estimated_value=lead_dict.get("estimated_value", 0.0),
        assigned_to=assigned_to_id,
        assigned_to_name=assigned_to_name,
        notes=[
            Note(
                id=n["id"],
                content=n["content"],
                created_by_id=n["created_by_id"],
                created_by_name=n["created_by_name"],
                created_at=n["created_at"]
            ) for n in lead_dict.get("notes", [])
        ],
        activity_trail=[
            ActivityLog(
                id=a["id"],
                action=a["action"],
                details=a["details"],
                performed_by_id=a.get("performed_by_id"),
                performed_by_name=a.get("performed_by_name"),
                created_at=a["created_at"]
            ) for a in lead_dict.get("activity_trail", [])
        ],
        created_at=lead_dict["created_at"],
        updated_at=lead_dict["updated_at"],
        follow_up_date=lead_dict.get("follow_up_date")
    )

# 1. Public / Admin: Capture a new lead
@router.post("", response_model=LeadResponse, status_code=status.HTTP_201_CREATED)
async def create_lead(lead_in: LeadCreate, current_user: Optional[dict] = Depends(get_current_user_optional)):
    db = get_database()
    
    creator_name = "Public Form"
    creator_id = None
    status_val = LeadStatus.NEW.value
    assigned_to_id = None
    
    if current_user:
        creator_name = current_user["username"]
        creator_id = current_user["id"]
        if lead_in.status:
            status_val = lead_in.status.value
        if lead_in.assigned_to:
            if current_user.get("role") == UserRole.ADMIN:
                assigned_to_id = None if lead_in.assigned_to == "unassigned" else lead_in.assigned_to
            elif lead_in.assigned_to == current_user["id"]:
                assigned_to_id = current_user["id"]

    notes_list = []
    activity_trail = []
    
    # Record lead creation activity
    if current_user:
        activity_trail.append({
            "id": str(uuid.uuid4()),
            "action": "created",
            "details": f"Lead manually created by {creator_name}",
            "performed_by_id": creator_id,
            "performed_by_name": creator_name,
            "created_at": datetime.utcnow()
        })
    else:
        activity_trail.append({
            "id": str(uuid.uuid4()),
            "action": "created",
            "details": "Lead captured via public form",
            "performed_by_id": creator_id,
            "performed_by_name": creator_name,
            "created_at": datetime.utcnow()
        })
    
    # If initial note is supplied, add it
    if lead_in.initial_note:
        note_id = str(uuid.uuid4())
        notes_list.append({
            "id": note_id,
            "content": lead_in.initial_note,
            "created_by_id": creator_id or "public",
            "created_by_name": creator_name if current_user else "Public Submission",
            "created_at": datetime.utcnow()
        })
        activity_trail.append({
            "id": str(uuid.uuid4()),
            "action": "note_added",
            "details": f"Initial note added: '{lead_in.initial_note[:30]}...'",
            "performed_by_id": creator_id,
            "performed_by_name": creator_name if current_user else "Public Submission",
            "created_at": datetime.utcnow()
        })

    lead_dict = {
        "first_name": lead_in.first_name,
        "last_name": lead_in.last_name,
        "email": lead_in.email,
        "phone": lead_in.phone,
        "company": lead_in.company,
        "status": status_val,
        "estimated_value": lead_in.estimated_value or 0.0,
        "assigned_to": assigned_to_id,
        "notes": notes_list,
        "activity_trail": activity_trail,
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "follow_up_date": lead_in.follow_up_date
    }
    
    result = await db["leads"].insert_one(lead_dict)
    lead_dict["_id"] = result.inserted_id
    
    return await to_lead_response(lead_dict, db)

# 2. Authenticated: List leads with search, pagination, and status/assignee filters
@router.get("", response_model=LeadListResponse)
async def list_leads(
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    status: Optional[str] = None,
    assigned_to: Optional[str] = None,
    q: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    db = get_database()
    filter_query = {}
    
    # 1. Status filter
    if status:
        filter_query["status"] = status
        
    # 2. Assignment filter
    if assigned_to:
        if assigned_to == "unassigned":
            filter_query["assigned_to"] = None
        else:
            filter_query["assigned_to"] = assigned_to
            
    # 3. Text search
    if q:
        filter_query["$or"] = [
            {"first_name": {"$regex": q, "$options": "i"}},
            {"last_name": {"$regex": q, "$options": "i"}},
            {"company": {"$regex": q, "$options": "i"}},
            {"email": {"$regex": q, "$options": "i"}}
        ]
        
    # If the current user is a MEMBER, should we restrict leads?
    # Requirement: "at least two roles - admin and member - and enforced permissions on both client and server."
    # Let's say: Members can view all leads, but they can only delete leads or assign them if they are Admin.
    # Alternatively, if they want tighter scope, members see only assigned leads. Let's make it so members can see all leads,
    # but let's give them a dashboard filter "My Assigned Leads" as default or let them toggle. This keeps collaboration easy.
    
    total = await db["leads"].count_documents(filter_query)
    pages = (total + size - 1) // size
    
    cursor = db["leads"].find(filter_query).sort("created_at", -1).skip((page - 1) * size).limit(size)
    leads_list = await cursor.to_list(length=size)
    
    items = []
    for lead in leads_list:
        items.append(await to_lead_response(lead, db))
        
    return LeadListResponse(
        items=items,
        total=total,
        page=page,
        pages=pages,
        size=size
    )

# 2b. Authenticated: Fetch analytics overview
@router.get("/analytics", response_model=AnalyticsResponse)
async def get_analytics(current_user: dict = Depends(get_current_user)):
    db = get_database()
    
    # Fetch all leads to build analytics
    cursor = db["leads"].find({})
    leads = await cursor.to_list(length=10000)
    
    total = len(leads)
    won = sum(1 for l in leads if l.get("status") == LeadStatus.WON.value)
    lost = sum(1 for l in leads if l.get("status") == LeadStatus.LOST.value)
    
    closed_count = won + lost
    conversion_rate = (won / closed_count * 100) if closed_count > 0 else 0.0
    
    active_statuses = {LeadStatus.NEW.value, LeadStatus.CONTACTED.value, LeadStatus.QUALIFIED.value}
    pipeline_value = sum(l.get("estimated_value", 0.0) or 0.0 for l in leads if l.get("status") in active_statuses)
    
    # status distribution dict mapping status value to count of leads
    status_dist = {s.value: 0 for s in LeadStatus}
    for l in leads:
        status_val = l.get("status", LeadStatus.NEW.value)
        status_dist[status_val] = status_dist.get(status_val, 0) + 1
        
    # Team users map to build leaderboard
    users_cursor = db["users"].find({})
    users = await users_cursor.to_list(length=1000)
    
    # Initialize leaderboard stats for all team members
    leaderboard_map = {}
    for u in users:
        u_id = str(u["_id"])
        leaderboard_map[u_id] = {
            "user_id": u_id,
            "username": u["username"],
            "won_count": 0,
            "pipeline_value": 0.0
        }
        
    for l in leads:
        assigned_id = l.get("assigned_to")
        if assigned_id and assigned_id in leaderboard_map:
            status_val = l.get("status")
            val = l.get("estimated_value", 0.0) or 0.0
            if status_val == LeadStatus.WON.value:
                leaderboard_map[assigned_id]["won_count"] += 1
            elif status_val in active_statuses:
                leaderboard_map[assigned_id]["pipeline_value"] += val
                
    # Sort leaderboard by won count, then by pipeline value desc
    leaderboard = sorted(
        leaderboard_map.values(),
        key=lambda x: (x["won_count"], x["pipeline_value"]),
        reverse=True
    )
    
    # Compile recent activity logs
    audit_logs = []
    for l in leads:
        lead_id = str(l["_id"])
        lead_name = f"{l.get('first_name', '')} {l.get('last_name', '')}".strip()
        for a in l.get("activity_trail", []):
            audit_logs.append({
                "lead_id": lead_id,
                "lead_name": lead_name,
                "action": a.get("action", "unknown"),
                "details": a.get("details", ""),
                "performed_by_name": a.get("performed_by_name"),
                "created_at": a.get("created_at") or datetime.utcnow()
            })
            
    # Sort by created_at desc and take top 25
    audit_logs = sorted(audit_logs, key=lambda x: x["created_at"], reverse=True)[:25]
    
    return {
        "total": total,
        "won": won,
        "conversion_rate": conversion_rate,
        "pipeline_value": pipeline_value,
        "status_distribution": status_dist,
        "leaderboard": leaderboard,
        "audit_logs": audit_logs
    }

# 3. Authenticated: Fetch a single lead
@router.get("/{lead_id}", response_model=LeadResponse)
async def get_lead(lead_id: str, current_user: dict = Depends(get_current_user)):
    db = get_database()
    try:
        lead = await db["leads"].find_one({"_id": ObjectId(lead_id)})
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid Lead ID format")
        
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found")
        
    return await to_lead_response(lead, db)

# 4. Authenticated: Update lead status (any user) and assignment (Admin only)
@router.patch("/{lead_id}", response_model=LeadResponse)
async def update_lead(
    lead_id: str,
    update_data: LeadUpdate,
    current_user: dict = Depends(get_current_user)
):
    db = get_database()
    try:
        lead = await db["leads"].find_one({"_id": ObjectId(lead_id)})
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid Lead ID format")
        
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found")
        
    updates = {}
    activity_entries = []
    now = datetime.utcnow()
    
    # Update Status (permitted for both Admin and Member)
    if update_data.status is not None:
        old_status = lead.get("status")
        new_status = update_data.status.value
        if old_status != new_status:
            updates["status"] = new_status
            activity_entries.append({
                "id": str(uuid.uuid4()),
                "action": "status_changed",
                "details": f"Status updated from '{old_status}' to '{new_status}'",
                "performed_by_id": current_user["id"],
                "performed_by_name": current_user["username"],
                "created_at": now
            })
            
    # Update Assignment (permitted for Admin ONLY)
    if update_data.assigned_to is not None:
        if current_user.get("role") != UserRole.ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only administrators can assign leads"
            )
            
        old_assignee_id = lead.get("assigned_to")
        new_assignee_id = None if update_data.assigned_to == "unassigned" else update_data.assigned_to
        
        if old_assignee_id != new_assignee_id:
            updates["assigned_to"] = new_assignee_id
            
            old_name = await resolve_username(old_assignee_id, db) if old_assignee_id else "Unassigned"
            new_name = await resolve_username(new_assignee_id, db) if new_assignee_id else "Unassigned"
            
            activity_entries.append({
                "id": str(uuid.uuid4()),
                "action": "assigned",
                "details": f"Assignment changed from '{old_name}' to '{new_name}'",
                "performed_by_id": current_user["id"],
                "performed_by_name": current_user["username"],
                "created_at": now
            })
            
    # Update Follow-up Date (permitted for both Admin and Member)
    if "follow_up_date" in update_data.model_fields_set:
        old_follow_up = lead.get("follow_up_date")
        new_follow_up = update_data.follow_up_date
        if old_follow_up != new_follow_up:
            updates["follow_up_date"] = new_follow_up
            formatted_date = new_follow_up.strftime("%Y-%m-%d") if new_follow_up else "None"
            activity_entries.append({
                "id": str(uuid.uuid4()),
                "action": "follow_up_scheduled",
                "details": f"Follow-up scheduled for {formatted_date}",
                "performed_by_id": current_user["id"],
                "performed_by_name": current_user["username"],
                "created_at": now
            })
            
    if updates:
        updates["updated_at"] = now
        await db["leads"].update_one(
            {"_id": ObjectId(lead_id)},
            {
                "$set": updates,
                "$push": {"activity_trail": {"$each": activity_entries}}
            }
        )
        # Fetch updated doc
        lead = await db["leads"].find_one({"_id": ObjectId(lead_id)})
        
    return await to_lead_response(lead, db)

# 5. Authenticated: Add a note to a lead
@router.post("/{lead_id}/notes", response_model=LeadResponse)
async def add_lead_note(
    lead_id: str,
    note_content: str = Query(..., min_length=1),
    current_user: dict = Depends(get_current_user)
):
    db = get_database()
    try:
        lead = await db["leads"].find_one({"_id": ObjectId(lead_id)})
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid Lead ID format")
        
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found")
        
    now = datetime.utcnow()
    note_id = str(uuid.uuid4())
    
    new_note = {
        "id": note_id,
        "content": note_content,
        "created_by_id": current_user["id"],
        "created_by_name": current_user["username"],
        "created_at": now
    }
    
    activity_entry = {
        "id": str(uuid.uuid4()),
        "action": "note_added",
        "details": f"Note added: '{note_content[:40]}...'",
        "performed_by_id": current_user["id"],
        "performed_by_name": current_user["username"],
        "created_at": now
    }
    
    await db["leads"].update_one(
        {"_id": ObjectId(lead_id)},
        {
            "$set": {"updated_at": now},
            "$push": {
                "notes": new_note,
                "activity_trail": activity_entry
            }
        }
    )
    
    updated_lead = await db["leads"].find_one({"_id": ObjectId(lead_id)})
    return await to_lead_response(updated_lead, db)

# 6. Admin Only: Delete a lead
@router.delete("/{lead_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_lead(lead_id: str, current_admin: dict = Depends(get_current_admin)):
    db = get_database()
    try:
        result = await db["leads"].delete_one({"_id": ObjectId(lead_id)})
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid Lead ID format")
        
    if result.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found")
        
    return None
