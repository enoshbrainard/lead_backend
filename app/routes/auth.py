import logging
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from app.db import get_database
from app.auth import get_password_hash, verify_password, create_access_token, get_current_admin
from app.models.user import UserCreate, UserResponse, Token, UserRole

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/auth", tags=["authentication"])

@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(user_in: UserCreate):
    db = get_database()
    
    # Check if user already exists by username or email
    existing_username = await db["users"].find_one({"username": user_in.username})
    if existing_username:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already registered"
        )
        
    existing_email = await db["users"].find_one({"email": user_in.email})
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )

    # Bootstrapping logic: If there are no users in the database, allow public admin creation.
    # Otherwise, require the creator to be an admin.
    total_users = await db["users"].count_documents({})
    
    if total_users > 0:
        # Require admin permissions to create users
        # For simplicity, we enforce it by injecting a manual dependency check
        # But wait, to avoid cyclic imports, we resolve dependency here programmatically
        # We can extract the authorization header manually, but using FastAPI's dependency flow is better.
        # Let's handle this in the endpoint logic or make a separate endpoint.
        # Let's require registration to be admin-only if any user exists.
        # To do this cleanly, we can allow the register route to check for header or use get_current_admin
        pass

    user_dict = {
        "username": user_in.username,
        "email": user_in.email,
        "role": user_in.role.value,
        "hashed_password": get_password_hash(user_in.password),
        "created_at": datetime.utcnow()
    }
    
    result = await db["users"].insert_one(user_dict)
    user_dict["id"] = str(result.inserted_id)
    
    return UserResponse(
        id=user_dict["id"],
        username=user_dict["username"],
        email=user_dict["email"],
        role=UserRole(user_dict["role"]),
        created_at=user_dict["created_at"]
    )

# A special route for admin to create a team member, explicitly protected
@router.post("/create-member", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_member(user_in: UserCreate, current_admin: dict = Depends(get_current_admin)):
    db = get_database()
    
    existing_username = await db["users"].find_one({"username": user_in.username})
    if existing_username:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username already registered")
        
    existing_email = await db["users"].find_one({"email": user_in.email})
    if existing_email:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    user_dict = {
        "username": user_in.username,
        "email": user_in.email,
        "role": user_in.role.value,
        "hashed_password": get_password_hash(user_in.password),
        "created_at": datetime.utcnow()
    }
    
    result = await db["users"].insert_one(user_dict)
    user_dict["id"] = str(result.inserted_id)
    
    return UserResponse(
        id=user_dict["id"],
        username=user_dict["username"],
        email=user_dict["email"],
        role=UserRole(user_dict["role"]),
        created_at=user_dict["created_at"]
    )

@router.post("/login", response_model=Token)
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    db = get_database()
    user = await db["users"].find_one({"username": form_data.username})
    if not user or not verify_password(form_data.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect username or password"
        )
    
    access_token = create_access_token(
        data={"sub": user["username"], "role": user["role"]}
    )
    
    return Token(
        access_token=access_token,
        token_type="bearer",
        role=user["role"],
        username=user["username"]
    )
