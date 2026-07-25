import logging
from motor.motor_asyncio import AsyncIOMotorClient
from app.config import settings

logger = logging.getLogger(__name__)

class Database:
    client: AsyncIOMotorClient = None
    db = None

db_helper = Database()

async def connect_to_mongo():
    logger.info("Connecting to MongoDB...")
    db_helper.client = AsyncIOMotorClient(settings.mongodb_uri)
    db_helper.db = db_helper.client[settings.database_name]
    logger.info("Connected to MongoDB database: %s", settings.database_name)
    
    # Initialize indexes
    await init_db_indexes()

async def close_mongo_connection():
    logger.info("Closing MongoDB connection...")
    if db_helper.client:
        db_helper.client.close()
        logger.info("MongoDB connection closed.")

async def init_db_indexes():
    # User indexes
    users_col = db_helper.db["users"]
    await users_col.create_index("username", unique=True)
    await users_col.create_index("email", unique=True)
    
    # Lead indexes
    leads_col = db_helper.db["leads"]
    await leads_col.create_index("status")
    await leads_col.create_index("assigned_to")
    await leads_col.create_index([
        ("first_name", "text"),
        ("last_name", "text"),
        ("company", "text"),
        ("email", "text")
    ])
    logger.info("Database indexes initialized.")

def get_database():
    return db_helper.db
