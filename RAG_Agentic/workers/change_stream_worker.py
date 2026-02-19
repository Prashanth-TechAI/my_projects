# workers/change_stream_worker.py
import asyncio
import logging
import hashlib
import json
from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorClient
from utils.config import settings, sanitize_company_name
from utils.embeddings import embedding_model
from services.qdrant_service import QdrantService
from utils.ref_mapping import async_replace_ids_with_names, clean_and_convert_value, flatten_dict
from utils.postgres_utils import (
    insert_documents_async,
    delete_document_async,
    create_schema_if_not_exists,
    REQUIRED_FIELDS
)

logger = logging.getLogger(__name__)
mongo = AsyncIOMotorClient(settings.MONGO_URI)
db = mongo[settings.MONGO_DB_NAME]
qdrant = QdrantService()

# Configuration for single company ingestion
TARGET_COMPANY_ID = "678611fa42a84c578c749155"  # Your specific company ID

GLOBAL_EXCLUDE_FIELDS = {'__v', 'original_id', 'hash'}
EXCLUDE_FIELDS_BY_COLLECTION = {
    "companies": {'superAdmin', 'createdAt', 'updatedAt', 'isSuperAdmin'},
    "leads": {'embedded', 'createdAt', 'leadNo', 'updatedAt'},
    "lead-notes": {'createdAt', 'updatedAt'},
    "lead-assignments": {'createdAt', 'updatedAt'},
    "projects": {
        'layoutPlanImages', 'govtApprovedDocuments', 'images', 'videos', 'brochure',
        'qrcode', 'documents', 'financialBankDetails', 'embedded'
    },
    "properties": {'createdAt', 'updatedAt', 'embedded', 'images'},
    "lands": {'embedded', 'createdAt', 'updatedAt', 'leaseAgreementDocs'},
    "property-bookings": {'documents', 'createdAt', 'updatedAt'},
    "property-payments": {'createdAt', 'updatedAt'},
    "broker-payments": {'createdAt', 'updatedAt'},
    "brokers": {'bankDetails', 'embedded', 'createdAt', 'updatedAt', 'realEstateLicenseDetails'},
    "tenants": {'avatar', 'rentAgreements', 'createdAt', 'updatedAt', 'members', 'embedded'},
    "rent-payments": {
        'embedded', 'createdAt', 'updatedAt', 'partialPayments',
        'paymentReceipt', 'startDate', 'endDate'
    },
    "contacts": {'createdAt', 'updatedAt', 'tags'},
    "campaigns": {'attachments', 'createdAt', 'updatedAt'},
    "campaign-templates": {'createdAt', 'updatedAt'},
    "documents-and-priorities": {'document', 'createdAt', 'updatedAt'},
    "miscellaneous-documents": {'url', 'createdAt', 'updatedAt'},
    "general-expenses": {'createdAt', 'updatedAt'},
    "lead-rotations": {'createdAt', 'updatedAt'}
}

COLLECTIONS_TO_EXTRACT = [
    "companies", "leads", "lead-notes", "lead-assignments", "projects", "properties", "lands",
    "property-bookings", "property-payments", "broker-payments", "brokers", "tenants",
    "rent-payments", "contacts", "campaigns", "campaign-templates",
    "documents-and-priorities", "miscellaneous-documents","general-expenses", "lead-rotations"
]

def compute_doc_hash(doc: dict) -> str:
    json_str = json.dumps(doc, sort_keys=True)
    return hashlib.md5(json_str.encode("utf-8")).hexdigest()

def build_deterministic_text(doc: dict) -> str:
    flat = flatten_dict(doc)
    return " ; ".join(f"{k}: {flat[k]}" for k in sorted(flat.keys()))

async def sync_to_qdrant_batch(schema: str, coll: str, docs: list):
    """Optimized batch sync to Qdrant."""
    if not docs:
        return
        
    logger.info(f"[BATCH SYNC] Processing {len(docs)} documents for {coll}")
    
    exclude_fields = GLOBAL_EXCLUDE_FIELDS.union(EXCLUDE_FIELDS_BY_COLLECTION.get(coll, set()))
    
    processed_docs = []
    for doc in docs:
        filtered = {k: v for k, v in doc.items() if k not in exclude_fields}
        doc_hash = compute_doc_hash(filtered)
        text = build_deterministic_text(filtered)
        
        payload = {
            "original_id": doc["original_id"],
            "Collection": coll.upper(),
            "text": text,
            "hash": doc_hash,
        }
        processed_docs.append(payload)
    
    # Use batch upsert for faster processing
    qdrant.upsert_documents_batch(schema, processed_docs, lambda texts: embedding_model.embed_documents(texts))

async def _handle_change(change, company_id: ObjectId, company_name: str):
    """Handle individual changes - only for the target company."""
    # Only process changes for our target company
    if str(company_id) != TARGET_COMPANY_ID:
        return
        
    schema = sanitize_company_name(company_name)
    await create_schema_if_not_exists(schema)
    qdrant.create_collection(schema)

    coll = change["ns"]["coll"]
    op = change["operationType"]

    if coll not in COLLECTIONS_TO_EXTRACT:
        return

    doc = None
    if op == "delete":
        _id = change["documentKey"]["_id"]
        await delete_document_async(schema, coll, str(_id))
        qdrant.delete_document(schema, str(_id))
        return

    if op in ("insert", "replace"):
        doc = change.get("fullDocument")
    elif op == "update":
        _id = change["documentKey"]["_id"]
        doc = await db[coll].find_one({"_id": _id})

    if not doc or str(doc.get("company")) != str(company_id):
        return

    enriched = await async_replace_ids_with_names(doc)
    clean = {k: clean_and_convert_value(v) for k, v in enriched.items()}
    clean["original_id"] = str(doc["_id"])
    clean.pop("_id", None)

    flat = flatten_dict(clean)
    flat["Collection"] = coll.title()

    required_keys = REQUIRED_FIELDS.get(coll.lower())
    if required_keys:
        flat = {k: v for k, v in flat.items() if k in required_keys or k == "original_id" or k == "Collection"}

    await insert_documents_async(schema, coll, [flat])
    await sync_to_qdrant_batch(schema, coll, [flat])

async def _watch_collection(company_id: ObjectId, company_name: str, coll: str):
    """Watch collection changes - only for target company."""
    # Only watch for our target company
    if str(company_id) != TARGET_COMPANY_ID:
        return
        
    pipeline = [{"$match": {"operationType": {"$in": ["insert", "update", "replace", "delete"]}}}]
    try:
        async with db[coll].watch(pipeline, full_document="updateLookup") as stream:
            async for change in stream:
                await _handle_change(change, company_id, company_name)
    except Exception as e:
        logger.error("Watcher crashed for %s/%s: %s", company_name, coll, e)
        await asyncio.sleep(5)
        asyncio.create_task(_watch_collection(company_id, company_name, coll))

async def extract_all_documents_for_company_batch(company_id: str):
    """Extract all documents for a single company using batch processing."""
    cid = ObjectId(company_id)
    company = await db["companies"].find_one({"_id": cid})
    if not company:
        logger.error(f"Company {company_id} not found!")
        return

    company_name = company.get("name", "unknown")
    schema = sanitize_company_name(company_name)
    
    logger.info(f"[BATCH EXTRACTION] Starting extraction for company: {company_name}")

    # Create schema and Qdrant collection
    qdrant.create_collection(schema)
    await create_schema_if_not_exists(schema)

    # Process company document
    exclude_fields = GLOBAL_EXCLUDE_FIELDS.union(EXCLUDE_FIELDS_BY_COLLECTION.get("companies", set()))
    clean = {k: clean_and_convert_value(v) for k, v in company.items() if k not in exclude_fields}
    clean["original_id"] = str(company["_id"])
    flat = flatten_dict(clean)
    flat["Collection"] = "Companies"

    text = build_deterministic_text(flat)
    vector = embedding_model.embed_query(text)
    payload = {
        "original_id": str(company["_id"]),
        "Collection": "COMPANIES",
        "text": text,
        "hash": compute_doc_hash(flat),
    }
    qdrant.upsert_documents_batch(schema, [payload], lambda texts: embedding_model.embed_documents(texts))

    # Process all collections in batches
    for coll in COLLECTIONS_TO_EXTRACT:
        logger.info(f"[BATCH EXTRACTION] Processing collection: {coll}")
        
        cursor = db[coll].find({"company": cid})
        docs = []
        
        async for raw in cursor:
            enriched = await async_replace_ids_with_names(raw)
            clean = {k: clean_and_convert_value(v) for k, v in enriched.items()}
            clean["original_id"] = str(raw["_id"])
            clean.pop("_id", None)

            flat = flatten_dict(clean)
            flat["Collection"] = coll.title()

            required_keys = REQUIRED_FIELDS.get(coll.lower())
            if required_keys:
                flat = {k: v for k, v in flat.items() if k in required_keys or k == "original_id" or k == "Collection"}

            docs.append(flat)

        if docs:
            logger.info(f"[BATCH EXTRACTION] Found {len(docs)} documents in {coll}")
            
            # Batch insert to PostgreSQL
            await insert_documents_async(schema, coll, docs)
            
            # Batch sync to Qdrant
            await sync_to_qdrant_batch(schema, coll, docs)
            
            logger.info(f"[BATCH EXTRACTION] Completed {coll} with {len(docs)} documents")
        else:
            logger.info(f"[BATCH EXTRACTION] No documents found in {coll}")

    logger.info(f"[BATCH EXTRACTION] Completed extraction for company: {company_name}")

async def start_workers():
    """Start workers for only the target company."""
    logger.info(f"[STARTUP] Starting workers for company: {TARGET_COMPANY_ID}")
    
    # Get only our target company
    company = await db["companies"].find_one({"_id": ObjectId(TARGET_COMPANY_ID)})
    if not company:
        logger.error(f"Target company {TARGET_COMPANY_ID} not found!")
        return
    
    company_name = company.get("name", "unknown_company")
    logger.info(f"[STARTUP] Found company: {company_name}")
    
    # Extract all documents for this company using batch processing
    await extract_all_documents_for_company_batch(TARGET_COMPANY_ID)
    
    # Start watchers for this company only
    for coll in COLLECTIONS_TO_EXTRACT:
        asyncio.create_task(_watch_collection(ObjectId(TARGET_COMPANY_ID), company_name, coll))
    
    logger.info(f"[STARTUP] All workers started for company: {company_name}")

# Remove the watch_new_companies function since we only want one company
