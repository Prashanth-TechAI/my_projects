import logging
from bson import ObjectId
from pymongo import MongoClient
from utils.config import settings

from pymongo import MongoClient
from utils.config import settings

mongo_client = MongoClient(settings.MONGO_URI)
db = mongo_client.get_database(settings.MONGO_DB_NAME)

print("[MONGO CONNECT] Connected to:", db.name)
print("Collections:", db.list_collection_names())


def find_company_doc(identifier: str):
    try:
        obj_id = ObjectId(identifier)
        doc = db["companies"].find_one({"_id": obj_id})
        if doc:
            return doc
    except Exception:
        pass
        return db["companies"].find_one({"name": identifier})