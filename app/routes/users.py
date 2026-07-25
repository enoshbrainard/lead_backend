import logging
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from bson import ObjectId

from app.db import get_database
from app.auth import get_current_user, get_current_admin, verify_password, get_password_hash
from app.models.user import UserResponse, UserRole, UserChangePassword

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/users", tags=["users"])

@router.get("", response_model=List[UserResponse])
async def list_users(current_user: dict = Depends(get_current_user)):
    db = get_database()
    
    # Fetch all users
    cursor = db["users"].find().sort("username", 1)
    users_list = await cursor.to_list(length=100)
    
    response = []
    for user in users_list:
        response.append(
            UserResponse(
                id=str(user["_id"]),
                username=user["username"],
                email=user["email"],
                role=UserRole(user["role"]),
                created_at=user["created_at"]
            )
        )
    return response

@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(user_id: str, current_admin: dict = Depends(get_current_admin)):
    db = get_database()
    
    # Avoid self-deletion
    if str(current_admin["id"]) == user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete your own admin account"
        )
        
    try:
        # Delete user
        result = await db["users"].delete_one({"_id": ObjectId(user_id)})
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid User ID format")
        
    if result.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        
    # Also unassign any leads assigned to this user
    await db["leads"].update_many(
        {"assigned_to": user_id},
        {"$set": {"assigned_to": None}}
    )
    
    return None

@router.patch("/me/password", status_code=status.HTTP_200_OK)
async def change_password(
    password_data: UserChangePassword,
    current_user: dict = Depends(get_current_user)
):
    db = get_database()
    
    # We need the hashed password from the DB to verify current password
    user_in_db = await db["users"].find_one({"_id": ObjectId(current_user["id"])})
    if not user_in_db:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        
    if not verify_password(password_data.current_password, user_in_db["hashed_password"]):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Incorrect current password")
        
    new_hashed_password = get_password_hash(password_data.new_password)
    
    await db["users"].update_one(
        {"_id": ObjectId(current_user["id"])},
        {"$set": {"hashed_password": new_hashed_password}}
    )
    
    return {"message": "Password updated successfully"}
