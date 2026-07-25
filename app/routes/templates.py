from fastapi import APIRouter, Depends, HTTPException, status
from typing import List
from datetime import datetime
from bson import ObjectId

from app.db import get_database
from app.auth import get_current_user
from app.models.template import TemplateCreate, TemplateUpdate, TemplateResponse
from app.models.user import UserRole

router = APIRouter(prefix="/api/templates", tags=["Templates"])

def to_template_response(doc: dict) -> dict:
    return {
        "id": str(doc["_id"]),
        "title": doc["title"],
        "subject": doc["subject"],
        "body": doc["body"],
        "created_by_id": doc["created_by_id"],
        "created_by_name": doc["created_by_name"],
        "created_at": doc["created_at"],
        "updated_at": doc["updated_at"]
    }

@router.post("", response_model=TemplateResponse, status_code=status.HTTP_201_CREATED)
async def create_template(
    template_in: TemplateCreate,
    current_user: dict = Depends(get_current_user)
):
    db = get_database()
    now = datetime.utcnow()
    
    doc = {
        "title": template_in.title,
        "subject": template_in.subject,
        "body": template_in.body,
        "created_by_id": current_user["id"],
        "created_by_name": current_user["username"],
        "created_at": now,
        "updated_at": now
    }
    
    result = await db["templates"].insert_one(doc)
    doc["_id"] = result.inserted_id
    return to_template_response(doc)

@router.get("", response_model=List[TemplateResponse])
async def list_templates(current_user: dict = Depends(get_current_user)):
    db = get_database()
    cursor = db["templates"].find({}).sort("created_at", -1)
    templates = await cursor.to_list(length=100)
    return [to_template_response(t) for t in templates]

@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_template(template_id: str, current_user: dict = Depends(get_current_user)):
    db = get_database()
    try:
        obj_id = ObjectId(template_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid Template ID")
        
    template = await db["templates"].find_one({"_id": obj_id})
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
        
    if current_user.get("role") != UserRole.ADMIN and template["created_by_id"] != current_user["id"]:
        raise HTTPException(status_code=403, detail="Not authorized to delete this template")
        
    await db["templates"].delete_one({"_id": obj_id})
    return None
