import os
import logging
import uuid
from dotenv import load_dotenv
from datasets import load_dataset
from qdrant_client import QdrantClient
from qdrant_client.http.models import VectorParams, Distance, PointStruct
from openai import OpenAI
from tqdm import tqdm
import time
from typing import List, Optional

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
QDRANT_URL     = os.getenv("QDRANT_URL")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")
COLLECTION_NAME = "caselaw"

client = OpenAI(api_key=OPENAI_API_KEY)
qdrant = QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY, timeout=60)

def setup_collection():
    try:
        collections = qdrant.get_collections().collections
        if any(col.name == COLLECTION_NAME for col in collections):
            qdrant.delete_collection(collection_name=COLLECTION_NAME)
        qdrant.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=1536, distance=Distance.COSINE)
        )
        logging.info(f"Collection '{COLLECTION_NAME}' created successfully")
    except Exception as e:
        logging.error(f"Failed to setup collection: {e}")
        raise

def chunking(text: str, chunk_size: int = 512, overlap: int = 50) -> List[str]:
    """Split text into overlapping chunks."""
    words = text.split()
    if len(words) <= chunk_size:
        return [text]
    
    chunks = []
    start = 0
    while start < len(words):
        end = min(start + chunk_size, len(words))
        chunk = " ".join(words[start:end])
        chunks.append(chunk)
        if end == len(words):
            break
        start += chunk_size - overlap
    return chunks

def get_embeddings(texts: List[str], max_retries: int = 5) -> List[List[float]]:
    for attempt in range(max_retries):
        try:
            response = client.embeddings.create(
                input=texts,
                model="text-embedding-3-small"
            )
            return [d.embedding for d in response.data]
        except Exception as e:
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt
                logging.warning(f"Embedding failed (attempt {attempt+1}), retrying in {wait_time}s: {e}")
                time.sleep(wait_time)
            else:
                logging.error(f"All embedding attempts failed: {e}")
                raise

def upsert_buffer(ids: List[str], chunks: List[str], metas: List[dict]):
    """Embed chunks and upsert to Qdrant."""
    vectors = get_embeddings(chunks)
    points = []
    
    for _id, text, vector, meta in zip(ids, chunks, vectors, metas):
        metadata = meta.get("metadata", {})
        payload = {
            "Content": text,
            "ID": _id,
            "Embedding-Model": "text-embedding-3-small",
            "MimeType": "text/plain",
            "ClassName": "TextNode",
            "Author": metadata.get("author", ""),
            "License": metadata.get("license", ""),
            "URL": metadata.get("url", "")
        }
        points.append(PointStruct(id=_id, vector=vector, payload=payload))
    
    qdrant.upsert(collection_name=COLLECTION_NAME, points=points)

def stream_and_ingest(batch_size: int = 150, max_docs: Optional[int] = 2000):
    dataset = load_dataset("common-pile/caselaw_access_project", split="train", streaming=True, )
    buffer_ids, buffer_chunks, buffer_meta = [], [], []
    total_chunks = 0
    
    for example in tqdm(dataset, desc="Processing documents"):
        text = example.get("text", "").strip()
        if not text:
            continue
        
        chunks = chunking(text, chunk_size=512, overlap=50)
        
        for chunk in chunks:
            buffer_ids.append(str(uuid.uuid4()))
            buffer_chunks.append(chunk)
            buffer_meta.append(example)
        
        if len(buffer_chunks) >= batch_size:
            upsert_buffer(buffer_ids, buffer_chunks, buffer_meta)
            total_chunks += len(buffer_chunks)
            logging.info(f"Processed {total_chunks} chunks")
            
            buffer_ids, buffer_chunks, buffer_meta = [], [], []
            
            if max_docs and total_chunks >= max_docs:
                break
    
    if buffer_chunks:
        upsert_buffer(buffer_ids, buffer_chunks, buffer_meta)
        total_chunks += len(buffer_chunks)
    
    logging.info(f"Ingestion complete! Total chunks: {total_chunks}")

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    setup_collection()
    stream_and_ingest(batch_size=150, max_docs=2000)
    logging.info("Pipeline complete!")