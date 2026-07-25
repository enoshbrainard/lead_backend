import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime

from app.config import settings
from app.db import connect_to_mongo, close_mongo_connection, get_database
from app.auth import get_password_hash
from app.routes import auth, leads, users, templates

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Bootstrapping default admin
async def seed_default_admin():
    db = get_database()
    admin_exists = await db["users"].find_one({"role": "admin"})
    if not admin_exists:
        logger.info("No admin user found. Creating default admin account...")
        admin_user = {
            "username": "admin",
            "email": "admin@lead.com",
            "role": "admin",
            "hashed_password": get_password_hash("spaceandtime"),
            "created_at": datetime.utcnow()
        }
        await db["users"].insert_one(admin_user)
        logger.info("Default admin account created: Username='admin', Password='spaceandtime'")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup actions
    await connect_to_mongo()
    await seed_default_admin()
    yield
    # Shutdown actions
    await close_mongo_connection()

app = FastAPI(
    title="Lead Management Platform API",
    description="Backend API for small sales teams to capture and manage leads",
    version="1.0.0",
    lifespan=lifespan
)

# Enable CORS for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For dev simplicity. Can be narrowed to local URL in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routes
app.include_router(auth.router)
app.include_router(leads.router)
app.include_router(users.router)
app.include_router(templates.router)

@app.get("/")
def read_root():
    return {"message": "Welcome to the Lead Management Platform API!"}
