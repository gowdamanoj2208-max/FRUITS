from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.errors import PyMongoError
from .config import settings

client = None
db = None
try:
    client = MongoClient(settings.mongo_uri, serverSelectionTimeoutMS=1500)
    client.admin.command("ping")
    db = client[settings.database_name]
    db.users.create_index("email", unique=True)
    for collection in ("scans", "inventory", "fruit_passports", "reports"):
        db[collection].create_index([("user_id", ASCENDING), ("scanned_at", DESCENDING)])
    db.inventory.create_index([("user_id", ASCENDING), ("inventory_id", ASCENDING)])
except PyMongoError:
    db = None

def collection(name):
    if db is None:
        return None
    return db[name]
