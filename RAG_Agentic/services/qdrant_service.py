# services/qdrant_service.py
import uuid
import hashlib
import logging
from typing import List, Dict, Any, Optional
from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, VectorParams, PointStruct

from utils.config import settings

logger = logging.getLogger(__name__)

def convert_point_id(id_str: str) -> str:
    """Convert a string to a UUID based on its MD5 hash."""
    md5_hash = hashlib.md5(id_str.encode("utf-8")).hexdigest()
    return str(uuid.UUID(md5_hash))

class QdrantService:
    """
    Optimized Qdrant service with batch operations.
    """
    def __init__(self):
        # Updated to use cloud Qdrant
        if settings.QDRANT_URL and settings.QDRANT_API_KEY:
            self.client = QdrantClient(
                url=settings.QDRANT_URL,
                api_key=settings.QDRANT_API_KEY
            )
        else:
            # Fallback to host/port configuration
            self.client = QdrantClient(
                host=settings.QDRANT_HOST, 
                port=settings.QDRANT_PORT
            )

    def create_collection(self, collection_name: str):
        existing = self.client.get_collections().collections
        if not any(c.name == collection_name for c in existing):
            self.client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(
                    size=settings.VECTOR_DIMENSION,
                    distance=Distance.COSINE
                )
            )
            logger.info(f"[QDRANT] Created collection: {collection_name}")
        else:
            logger.info(f"[QDRANT] Collection '{collection_name}' already exists.")

    def upsert_documents_batch(self, collection_name: str, documents: List[Dict], embed_fn, batch_size: int = 100):
        """
        Optimized bulk upsert with batch processing.
        """
        if not documents:
            return

        logger.info(f"[QDRANT] Starting batch upsert of {len(documents)} documents to '{collection_name}'...")
        
        # Process documents in batches
        for i in range(0, len(documents), batch_size):
            batch = documents[i:i + batch_size]
            self._process_batch(collection_name, batch, embed_fn)
            
        logger.info(f"[QDRANT] Completed batch upsert of {len(documents)} documents to '{collection_name}'.")

    def _process_batch(self, collection_name: str, documents: List[Dict], embed_fn):
        """Process a batch of documents efficiently."""
        if not documents:
            return

        # Prepare texts for batch embedding
        texts_to_embed = []
        docs_to_process = []
        
        for doc in documents:
            doc_id = doc.get("original_id")
            if not doc_id:
                doc_id = uuid.uuid4().hex
            valid_id = convert_point_id(str(doc_id))
            
            text = doc.get("text") or " ; ".join(f"{k}: {v}" for k, v in doc.items())
            new_hash = hashlib.md5(text.encode("utf-8")).hexdigest()
                
            texts_to_embed.append(text)
            docs_to_process.append({
                'doc': doc,
                'valid_id': valid_id,
                'text': text,
                'hash': new_hash
            })

        if not docs_to_process:
            logger.info(f"[QDRANT] Batch: No documents to process.")
            return

        # Batch embed all texts at once
        logger.info(f"[QDRANT] Embedding {len(texts_to_embed)} texts...")
        try:
            vectors = embed_fn(texts_to_embed)
        except Exception as e:
            logger.error(f"[QDRANT] Batch embedding failed: {e}")
            return

        # Create points for batch upsert
        points = []
        for i, doc_info in enumerate(docs_to_process):
            payload = doc_info['doc'].copy()
            payload["text"] = doc_info['text']
            payload["hash"] = doc_info['hash']
            
            # Handle both single vector and batch vectors
            if isinstance(vectors, list) and len(vectors) > 0:
                if isinstance(vectors[0], list):  # Batch of vectors
                    vector = vectors[i]
                else:  # Single vector
                    vector = vectors
            else:
                vector = vectors
                
            points.append(PointStruct(
                id=doc_info['valid_id'],
                vector=vector,
                payload=payload
            ))

        # Batch upsert all points
        if points:
            try:
                self.client.upsert(collection_name=collection_name, points=points)
                logger.info(f"[QDRANT] Upserted {len(points)} documents in batch.")
            except Exception as e:
                logger.error(f"[QDRANT] Batch upsert failed: {e}")

    def upsert_documents(self, collection_name: str, documents: list, embed_fn):
        """
        Legacy method - now uses optimized batch processing.
        """
        self.upsert_documents_batch(collection_name, documents, embed_fn)

    def delete_document(self, collection_name: str, doc_id: str):
        valid_id = convert_point_id(doc_id)
        self.client.delete(collection_name=collection_name, points_selector={"ids": [valid_id]})
        logger.info(f"[QDRANT] Deleted document {valid_id} from '{collection_name}'.")

    def search(self, collection_name: str, query_vector: list, limit: int = 10):
        return self.client.search(
            collection_name=collection_name,
            query_vector=query_vector,
            limit=limit,
            with_payload=True
        )