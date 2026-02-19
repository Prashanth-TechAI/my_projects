import os
import json
import logging
import uuid
import time
import hashlib
import sys
import signal
import threading
from datetime import datetime
from typing import List, Optional, Dict, Tuple
from dataclasses import dataclass, asdict
from dotenv import load_dotenv
from datasets import load_dataset
from qdrant_client import QdrantClient
from qdrant_client.http.models import VectorParams, Distance, PointStruct
from qdrant_client.http.exceptions import UnexpectedResponse
from openai import OpenAI
import openai
from tqdm import tqdm
from prefect import flow, task, get_run_logger
from prefect.cache_policies import NO_CACHE

load_dotenv()

os.environ["PREFECT_API_KEY"] = os.getenv("PREFECT_API_KEY", "")
os.environ["PREFECT_API_URL"] = os.getenv("PREFECT_URL", "")

@dataclass
class Config:
    openai_api_key: str = os.getenv("OPENAI_API_KEY")
    qdrant_url: str = os.getenv("QDRANT_URL") 
    qdrant_api_key: str = os.getenv("QDRANT_API_KEY")
    collection_name: str = "caselaw_data"
    dataset_name: str = "common-pile/caselaw_access_project"
    batch_size: int = 1000
    chunk_size: int = 512
    overlap: int = 50
    embedding_model: str = "text-embedding-3-small"
    max_retries: int = 5
    base_retry_delay: float = 1.0
    max_retry_delay: float = 60.0
    openai_timeout: int = 30
    qdrant_timeout: int = 120
    openai_requests_per_minute: int = 3000
    openai_tokens_per_minute: int = 1000000
    checkpoint_file: str = "ingestion_checkpoint.json"
    checkpoint_interval: int = 50
    log_level: str = "INFO"
    
    def __post_init__(self):
        """Validate configuration after initialization."""
        self.validate_config()
    
    def validate_config(self):
        """Validate critical configuration parameters."""
        if not self.openai_api_key or len(self.openai_api_key.strip()) < 10:
            raise ValueError("Invalid or missing OPENAI_API_KEY")
        
        if not self.qdrant_url or not self.qdrant_url.startswith(('http://', 'https://')):
            raise ValueError("Invalid or missing QDRANT_URL")
        
        if not self.qdrant_api_key or len(self.qdrant_api_key.strip()) < 10:
            raise ValueError("Invalid or missing QDRANT_API_KEY")
        
        if self.batch_size <= 0 or self.batch_size > 1000:
            raise ValueError("Batch size must be between 1 and 1000")
        
        if self.chunk_size <= 0 or self.chunk_size > 8192:
            raise ValueError("Chunk size must be between 1 and 8192")

@dataclass 
class IngestionState:
    """Tracks ingestion progress and failed operations."""
    total_chunks_processed: int = 0
    total_documents_processed: int = 0
    last_checkpoint_time: Optional[str] = None
    failed_batches: List[Dict] = None
    
    def __post_init__(self):
        if self.failed_batches is None:
            self.failed_batches = []

class Shutdown:
    def __init__(self):
        self.shutdown = False
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)
    
    def signal_handler(self, signum, frame):
        logging.info(f"Received signal {signum}. Initiating shutdown")
        self.shutdown = True

class RateLimiter:
    """Thread-safe rate limiter for API requests and token usage with memory management."""
    
    def __init__(self, requests_per_minute: int, tokens_per_minute: int):
        self.requests_per_minute = requests_per_minute
        self.tokens_per_minute = tokens_per_minute
        self.request_times = []
        self.token_usage = []
        self.lock = threading.Lock()
        self.max_history_size = 10000  # Prevent unbounded memory growth
    
    def wait_if_needed(self, estimated_tokens: int = 1000):
        """Wait if rate limits would be exceeded."""
        with self.lock:
            now = time.time()
            
            # Clean up old entries and limit memory usage
            self.request_times = [t for t in self.request_times if now - t < 60][-self.max_history_size:]
            self.token_usage = [(t, tokens) for t, tokens in self.token_usage if now - t < 60][-self.max_history_size:]
            
            if len(self.request_times) >= self.requests_per_minute:
                sleep_time = 60 - (now - self.request_times[0])
                if sleep_time > 0:
                    time.sleep(sleep_time)
            
            current_tokens = sum(tokens for _, tokens in self.token_usage)
            if current_tokens + estimated_tokens > self.tokens_per_minute:
                sleep_time = 60 - (now - self.token_usage[0][0]) if self.token_usage else 0
                if sleep_time > 0:
                    time.sleep(sleep_time)
            
            self.request_times.append(now)
            self.token_usage.append((now, estimated_tokens))

class CircuitBreaker:
    """Circuit breaker pattern for handling cascading failures."""
    
    def __init__(self, failure_threshold: int = 5, timeout: int = 60):
        self.failure_threshold = failure_threshold
        self.timeout = timeout
        self.failure_count = 0
        self.last_failure_time = None
        self.state = 'CLOSED'  # CLOSED, OPEN, HALF_OPEN
        self.lock = threading.Lock()
    
    def call(self, func, *args, **kwargs):
        """Execute function with circuit breaker protection."""
        with self.lock:
            if self.state == 'OPEN':
                if time.time() - self.last_failure_time > self.timeout:
                    self.state = 'HALF_OPEN'
                else:
                    raise Exception("Circuit breaker is OPEN")
            
            try:
                result = func(*args, **kwargs)
                if self.state == 'HALF_OPEN':
                    self.state = 'CLOSED'
                    self.failure_count = 0
                return result
            except Exception as e:
                self.failure_count += 1
                self.last_failure_time = time.time()
                
                if self.failure_count >= self.failure_threshold:
                    self.state = 'OPEN'
                
                raise e

class CaselawIngestionPipeline:
    """Main pipeline for ingesting caselaw data into Qdrant vector database."""
    
    def __init__(self, config: Config):
        self.config = config
        self.shutdown_handler = Shutdown()
        self.rate_limiter = RateLimiter(
            config.openai_requests_per_minute,
            config.openai_tokens_per_minute
        )
        self.openai_circuit_breaker = CircuitBreaker(failure_threshold=5, timeout=60)
        self.qdrant_circuit_breaker = CircuitBreaker(failure_threshold=3, timeout=30)
        self.setup_logging()
        self.initialize_clients()
        self.state = self.load_state()
        logging.info("Pipeline initialized successfully")
    
    def setup_logging(self):
        """Configure logging with appropriate format and level."""
        log_format = '%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s'
        
        # Create custom filter to avoid logging sensitive information
        class SensitiveDataFilter(logging.Filter):
            def filter(self, record):
                # Mask any potential API keys in log messages
                if hasattr(record, 'msg'):
                    msg = str(record.msg)
                    # Replace potential API key patterns
                    import re
                    record.msg = re.sub(r'sk-[a-zA-Z0-9]{48}', 'sk-***MASKED***', msg)
                    record.msg = re.sub(r'Bearer [a-zA-Z0-9]{32,}', 'Bearer ***MASKED***', record.msg)
                return True
        
        console_handler = logging.StreamHandler()
        console_handler.setLevel(getattr(logging, self.config.log_level))
        console_handler.setFormatter(logging.Formatter(log_format))
        console_handler.addFilter(SensitiveDataFilter())
        
        logging.basicConfig(
            level=getattr(logging, self.config.log_level),
            handlers=[console_handler],
            format=log_format
        )
    
    def initialize_clients(self):
        """Initialize and test OpenAI and Qdrant client connections."""
        try:
            self.openai_client = OpenAI(
                api_key=self.config.openai_api_key,
                timeout=self.config.openai_timeout
            )
            
            self.qdrant_client = QdrantClient(
                url=self.config.qdrant_url,
                api_key=self.config.qdrant_api_key,
                timeout=self.config.qdrant_timeout
            )
            
            self.test_connections()
            logging.info("Client connections established successfully")
            
        except Exception as e:
            logging.error(f"Failed to initialize clients: {e}")
            raise
    
    def cleanup_resources(self):
        """Clean up resources on shutdown."""
        try:
            if hasattr(self, 'openai_client'):
                # OpenAI client doesn't need explicit cleanup but we can clear the reference
                self.openai_client = None
            
            if hasattr(self, 'qdrant_client'):
                # Qdrant client cleanup
                self.qdrant_client = None
            
            logging.info("Resources cleaned up successfully")
        except Exception as e:
            logging.error(f"Error during resource cleanup: {e}")
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.cleanup_resources()
    
    @task(retries=3, retry_delay_seconds=5, cache_policy=NO_CACHE)
    def test_connections(self):
        """Verify client connections are working."""
        logger = get_run_logger()
        try:
            # Test OpenAI with circuit breaker
            self.openai_circuit_breaker.call(
                self.openai_client.embeddings.create,
                input=["test"],
                model=self.config.embedding_model
            )
            
            # Test Qdrant with circuit breaker
            self.qdrant_circuit_breaker.call(
                self.qdrant_client.get_collections
            )
            
            logger.info("Connection test passed successfully")
            
        except Exception as e:
            logger.error(f"Connection test failed: {e}")
            raise
    
    def load_state(self) -> IngestionState:
        """Load ingestion progress from checkpoint file."""
        if os.path.exists(self.config.checkpoint_file):
            try:
                with open(self.config.checkpoint_file, 'r') as f:
                    data = json.load(f)
                    state = IngestionState(**data)
                    logging.info(f"Loaded checkpoint: {state.total_chunks_processed} chunks processed")
                    return state
            except Exception as e:
                logging.warning(f"Failed to load checkpoint: {e}. Starting fresh.")
        
        return IngestionState()
    
    @task(cache_policy=NO_CACHE)
    def save_state(self):
        """Save current ingestion progress to checkpoint file."""
        logger = get_run_logger()
        try:
            self.state.last_checkpoint_time = datetime.now().isoformat()
            with open(self.config.checkpoint_file, 'w') as f:
                json.dump(asdict(self.state), f, indent=2)
            logger.debug("Checkpoint saved successfully")
        except Exception as e:
            logger.error(f"Failed to save checkpoint: {e}")
    
    @task(retries=3, retry_delay_seconds=5, cache_policy=NO_CACHE)
    def setup_collection(self):
        logger = get_run_logger()
        try:
            collections = self.qdrant_circuit_breaker.call(
                self.qdrant_client.get_collections
            ).collections
            
            collection_exists = any(col.name == self.config.collection_name for col in collections)
            if collection_exists:
                logger.info(f"Collection '{self.config.collection_name}' already exists")
                return
            
            self.qdrant_circuit_breaker.call(
                self.qdrant_client.create_collection,
                collection_name=self.config.collection_name,
                vectors_config=VectorParams(
                    size=1536,
                    distance=Distance.COSINE
                )
            )
            logger.info(f"Collection '{self.config.collection_name}' created successfully")
            
        except Exception as e:
            logger.error(f"Failed to setup collection: {e}")
            raise
    
    @task(retries=2, retry_delay_seconds=10, cache_policy=NO_CACHE)
    def get_streaming_dataset(self):
        logger = get_run_logger()
        try:
            dataset = load_dataset(self.config.dataset_name, split="train", streaming=True)
            logger.info("Successfully loaded streaming dataset")
            return dataset
        except Exception as e:
            logger.error(f"Failed to load streaming dataset: {e}")
            raise
    
    def chunking(self, text: str) -> List[str]:
        """Split text into overlapping chunks for processing."""
        if not text or not text.strip():
            return []
        
        # Input validation
        if len(text) > 1000000:  # 1MB limit for safety
            logging.warning(f"Text too large ({len(text)} chars), truncating to 1MB")
            text = text[:1000000]
        
        words = text.split()
        if len(words) <= self.config.chunk_size:
            return [text.strip()]
        
        chunks = []
        start = 0
        
        while start < len(words):
            end = min(start + self.config.chunk_size, len(words))
            chunk = " ".join(words[start:end]).strip()
            
            if chunk:
                chunks.append(chunk)
            
            if end == len(words):
                break
                
            start += self.config.chunk_size - self.config.overlap
        
        return chunks
    
    @task(retries=3, retry_delay_seconds=5, cache_policy=NO_CACHE)
    def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings with exponential backoff retry logic."""
        logger = get_run_logger()
        if not texts:
            return []
        
        # Input validation
        if len(texts) > 2048:  # OpenAI batch limit
            raise ValueError(f"Too many texts in batch: {len(texts)}")
        
        estimated_tokens = sum(len(text.split()) * 1.3 for text in texts)
        self.rate_limiter.wait_if_needed(int(estimated_tokens))
        
        for attempt in range(self.config.max_retries):
            try:
                response = self.openai_circuit_breaker.call(
                    self.openai_client.embeddings.create,
                    input=texts,
                    model=self.config.embedding_model
                )
                logger.debug(f"Generated embeddings for {len(texts)} texts")
                return [d.embedding for d in response.data]
                
            except (openai.RateLimitError, openai.APITimeoutError) as e:
                wait_time = min(
                    self.config.base_retry_delay * (2 ** attempt),
                    self.config.max_retry_delay
                )
                logger.warning(f"API error (attempt {attempt+1}), waiting {wait_time}s: {type(e).__name__}")
                time.sleep(wait_time)
                
            except Exception as e:
                if attempt < self.config.max_retries - 1:
                    wait_time = min(
                        self.config.base_retry_delay * (2 ** attempt),
                        self.config.max_retry_delay
                    )
                    logger.warning(f"Embedding failed (attempt {attempt+1}), retrying in {wait_time}s: {type(e).__name__}")
                    time.sleep(wait_time)
                else:
                    logger.error(f"All embedding attempts failed: {type(e).__name__}")
                    raise
        
        raise Exception("Max retries exceeded for embeddings")
    
    @task(retries=3, retry_delay_seconds=5, cache_policy=NO_CACHE)
    def upsert_to_qdrant(self, points: List[PointStruct]) -> bool:
        """Insert points into Qdrant with retry logic."""
        logger = get_run_logger()
        if not points:
            return True
        
        # Input validation
        if len(points) > 1000:  # Reasonable batch limit
            raise ValueError(f"Too many points in batch: {len(points)}")
        
        for attempt in range(self.config.max_retries):
            try:
                self.qdrant_circuit_breaker.call(
                    self.qdrant_client.upsert,
                    collection_name=self.config.collection_name,
                    points=points
                )
                logger.debug(f"Successfully upserted {len(points)} points to Qdrant")
                return True
                
            except (UnexpectedResponse, Exception) as e:
                if attempt < self.config.max_retries - 1:
                    wait_time = min(
                        self.config.base_retry_delay * (2 ** attempt),
                        self.config.max_retry_delay
                    )
                    logger.warning(f"Qdrant upsert failed (attempt {attempt+1}), retrying in {wait_time}s: {type(e).__name__}")
                    time.sleep(wait_time)
                else:
                    logger.error(f"All Qdrant upsert attempts failed: {type(e).__name__}")
                    return False
        
        return False
    
    def create_stable_id(self, record_id: str, chunk_index: int) -> str:
        """Generate deterministic ID for each chunk."""
        # Input validation
        if not record_id or not isinstance(record_id, str):
            record_id = f"unknown_{int(time.time())}"
        
        content = f"{record_id}::{chunk_index}"
        return hashlib.md5(content.encode()).hexdigest()
    
    @task(cache_policy=NO_CACHE)
    def process_batch(self, batch_data: List[Tuple[str, str, dict]]) -> bool:
        """Process a batch of text chunks into vector embeddings."""
        logger = get_run_logger()
        if not batch_data:
            return True
        
        try:
            ids, chunks, metas = zip(*batch_data)
            vectors = self.get_embeddings.submit(list(chunks)).result()
            
            if len(vectors) != len(chunks):
                logger.error(f"Embedding count mismatch: {len(vectors)} != {len(chunks)}")
                return False
            
            points = []
            for _id, text, vector, meta in zip(ids, chunks, vectors, metas):
                metadata = meta.get("metadata", {}) if isinstance(meta, dict) else {}
                
                # Sanitize payload data
                payload = {
                    "Content": str(text)[:10000],  # Limit content size
                    "ID": str(_id),
                    "Embedding-Model": self.config.embedding_model,
                    "MimeType": "text/plain",
                    "Class Name": "TextNode",
                    "Author": str(metadata.get("author", ""))[:500],  # Limit field sizes
                    "License": str(metadata.get("license", ""))[:500],
                    "URL": str(metadata.get("url", ""))[:1000]
                }
                points.append(PointStruct(id=_id, vector=vector, payload=payload))
            
            success = self.upsert_to_qdrant.submit(points).result()
            
            if success:
                self.state.total_chunks_processed += len(points)
                logger.info(f"Processed batch: {len(points)} chunks. Total: {self.state.total_chunks_processed}")
            else:
                self.record_failed_batch(len(batch_data), "Upsert failed after retries")
                logger.error(f"Failed to process batch of {len(batch_data)} chunks")
            
            return success
            
        except Exception as e:
            logger.error(f"Unexpected error processing batch: {type(e).__name__}")
            self.record_failed_batch(len(batch_data), str(e))
            return False
    
    def record_failed_batch(self, batch_size: int, error: str):
        """Record failed batch information for debugging."""
        failed_batch = {
            "timestamp": datetime.now().isoformat(),
            "batch_size": batch_size,
            "error": str(error)[:1000]  # Limit error message size
        }
        self.state.failed_batches.append(failed_batch)
        
        # Limit failed batches history to prevent memory growth
        if len(self.state.failed_batches) > 1000:
            self.state.failed_batches = self.state.failed_batches[-1000:]
    
    @task(cache_policy=NO_CACHE)
    def stream_and_ingest(self):
        logger = get_run_logger()
        try:
            dataset = self.get_streaming_dataset.submit().result()
            
            if self.state.total_documents_processed > 0:
                logger.info(f"Skipping {self.state.total_documents_processed} processed documents")
                dataset = dataset.skip(self.state.total_documents_processed)
            
            buffer = []
            batch_count = 0
            documents_processed = 0
            pbar = tqdm(desc="Processing documents", unit="docs")
            
            for example in dataset:
                if self.shutdown_handler.shutdown:
                    logger.info("shutdown requested. Saving progress and exiting")
                    break
                
                # Input validation
                if not isinstance(example, dict):
                    documents_processed += 1
                    pbar.update(1)
                    continue
                
                text = example.get("text", "").strip()
                if not text or len(text) < 10:  # Skip very short texts
                    documents_processed += 1
                    pbar.update(1)
                    continue
                
                chunks = self.chunking(text)
                if not chunks:
                    documents_processed += 1
                    pbar.update(1)
                    continue
                
                for chunk_idx, chunk in enumerate(chunks):
                    stable_id = self.create_stable_id(
                        example.get("id", f"doc_{self.state.total_documents_processed + documents_processed}"), 
                        chunk_idx
                    )
                    buffer.append((stable_id, chunk, example))
                
                documents_processed += 1
                pbar.update(1)
                pbar.set_postfix({
                    'chunks_buffered': len(buffer),
                    'total_chunks': self.state.total_chunks_processed,
                    'batches': batch_count
                })
                
                if len(buffer) >= self.config.batch_size:
                    self.process_batch.submit(buffer).result()
                    buffer = []
                    batch_count += 1
                    
                    self.state.total_documents_processed += documents_processed
                    documents_processed = 0
                    
                    if batch_count % self.config.checkpoint_interval == 0:
                        self.save_state.submit().result()
                        logger.info(f"Checkpoint saved at batch {batch_count}")
            
            if buffer:
                self.process_batch.submit(buffer).result()
                self.state.total_documents_processed += documents_processed
            
            pbar.close()
            self.save_state.submit().result()
            
            logger.info(f"""
            Ingestion completed!
            - Total documents processed: {self.state.total_documents_processed:,}
            - Total chunks processed: {self.state.total_chunks_processed:,}
            - Failed batches: {len(self.state.failed_batches)}
            """)
            
            if self.state.failed_batches:
                logger.warning("Some batches failed. Check logs for details.")
            
        except Exception as e:
            logger.error(f"Critical error in ingestion pipeline: {type(e).__name__}")
            self.save_state.submit().result()
            raise

    @flow(name=f"Caselaw_Ingestion_{uuid.uuid4()}", log_prints=True)
    def run(self) -> None:
        """Execute the full pipeline as a Prefect flow."""
        logger = get_run_logger()
        try:
            start_time = time.time()
            logger.info("Starting Caselaw Ingestion Pipeline")
            
            self.setup_collection()
            
            self.stream_and_ingest()
            
            total_time = time.time() - start_time
            logger.info(f"Pipeline completed successfully in {total_time:.2f} seconds!")
            
        except Exception as e:
            logger.error(f"Pipeline failed: {type(e).__name__}")
            raise
        finally:
            self.cleanup_resources()

def main():
    try:
        config = Config()  # This will automatically validate on initialization
        
        # Use context manager for proper resource cleanup
        with CaselawIngestionPipeline(config) as pipeline:
            pipeline.run()
            logging.info("Pipeline completed successfully!")
        
    except KeyboardInterrupt:
        logging.info("Process interrupted by user")
        sys.exit(0)
    except ValueError as e:
        logging.error(f"Configuration error: {e}")
        sys.exit(1)
    except Exception as e:
        logging.error(f"Pipeline failed: {type(e).__name__}: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()