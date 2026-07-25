import os
import pytest
from httpx import AsyncClient
from motor.motor_asyncio import AsyncIOMotorClient

# Set test environment database name before importing the app
os.environ["DATABASE_NAME"] = "test_lead_db_pytest"

from app.main import app
from app.db import db_helper, get_database
from app.config import settings

@pytest.fixture(scope="function", autouse=True)
async def setup_test_db():
    # Force Motor client to connect using the current test function's event loop
    db_helper.client = AsyncIOMotorClient(settings.mongodb_uri)
    db_helper.db = db_helper.client["test_lead_db_pytest"]
    
    db = get_database()
    
    # Clean database before testing
    await db["users"].delete_many({})
    await db["leads"].delete_many({})
    
    yield
    
    # Clean database after testing
    await db["users"].delete_many({})
    await db["leads"].delete_many({})
    db_helper.client.close()

@pytest.fixture
async def client():
    # httpx.AsyncClient will trigger the ASGI application lifespan
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac
