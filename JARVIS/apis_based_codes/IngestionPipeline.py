import os
import json
import time
import uuid
from datetime import datetime, timezone
from typing import List, Dict, Optional, Tuple, Any
import hashlib
from dataclasses import dataclass
import asyncio
import aiofiles
from concurrent.futures import ThreadPoolExecutor
import threading

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance, VectorParams, PointStruct, Filter, 
    FieldCondition, DatetimeRange, SearchRequest,
    CreateCollection, UpdateCollection, CollectionInfo
)
from sentence_transformers import SentenceTransformer
import numpy as np
from openai import OpenAI
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

# Configuration
CHUNK_SIZE = 200
OVERLAP_SIZE = 10
VECTOR_SIZE = 384  # all-MiniLM-L6-v2 embedding size
MAX_RETRIES = 3
BATCH_SIZE = 100
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

# Collection names
CONVERSATION_COLLECTION = "jarvis_conversations"
USER_DATA_COLLECTION = "user_data"

@dataclass
class ConversationChunk:
    id: str
    text: str
    timestamp: datetime
    conversation_id: str
    chunk_index: int
    user_message: str
    assistant_response: str
    topic_keywords: List[str]
    embedding: Optional[List[float]] = None

@dataclass
class ConversationMetadata:
    conversation_id: str
    start_time: datetime
    end_time: datetime
    total_chunks: int
    main_topics: List[str]
    summary: str

class FastEmbeddingGenerator:
    def __init__(self):
        self.model = SentenceTransformer(EMBEDDING_MODEL)
        self.model.max_seq_length = 512
        
    def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings in batch for faster processing"""
        embeddings = self.model.encode(texts, batch_size=32, show_progress_bar=False)
        return embeddings.tolist()
    
    def generate_single_embedding(self, text: str) -> List[float]:
        """Generate single embedding"""
        embedding = self.model.encode([text], show_progress_bar=False)
        return embedding[0].tolist()

class ConversationChunker:
    def __init__(self, chunk_size: int = CHUNK_SIZE, overlap: int = OVERLAP_SIZE):
        self.chunk_size = chunk_size
        self.overlap = overlap
    
    def chunk_conversation(self, user_msg: str, assistant_msg: str, metadata: Dict) -> List[Dict]:
        """Chunk a conversation exchange into overlapping segments"""
        full_text = f"User: {user_msg}\nAssistant: {assistant_msg}"
        words = full_text.split()
        
        chunks = []
        start_idx = 0
        chunk_index = 0
        
        while start_idx < len(words):
            end_idx = min(start_idx + self.chunk_size, len(words))
            chunk_words = words[start_idx:end_idx]
            chunk_text = " ".join(chunk_words)
            
            # Extract keywords/topics from the chunk
            keywords = self._extract_keywords(chunk_text)
            
            chunk_data = {
                'text': chunk_text,
                'chunk_index': chunk_index,
                'user_message': user_msg,
                'assistant_response': assistant_msg,
                'topic_keywords': keywords,
                'timestamp': metadata.get('timestamp', datetime.now(timezone.utc)),
                'conversation_id': metadata.get('conversation_id', str(uuid.uuid4()))
            }
            
            chunks.append(chunk_data)
            chunk_index += 1
            
            # Move start index forward, considering overlap
            if end_idx >= len(words):
                break
            start_idx = max(start_idx + self.chunk_size - self.overlap, start_idx + 1)
        
        return chunks
    
    def _extract_keywords(self, text: str) -> List[str]:
        """Simple keyword extraction based on common patterns"""
        # Remove common words and extract meaningful terms
        stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by', 'is', 'are', 'was', 'were', 'i', 'you', 'he', 'she', 'it', 'we', 'they', 'user', 'assistant'}
        words = text.lower().replace('user:', '').replace('assistant:', '').split()
        keywords = [word.strip('.,!?;:"()[]') for word in words 
                   if len(word) > 3 and word.lower() not in stop_words]
        
        # Return unique keywords, limited to top 10
        return list(set(keywords))[:10]

class QdrantManager:
    def __init__(self):
        self.client = QdrantClient(
            url="https://80ba140e-a90a-41c7-98d5-17bd7f2d4ca2.eu-west-2-0.aws.cloud.qdrant.io:6333",
            api_key="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJhY2Nlc3MiOiJtIn0.4B81xGdZR230G8xqv6JMH3KV4OdFnPSgS62VXgq2jf4"
        )
        self._ensure_collections()
    
    def _ensure_collections(self):
        """Ensure required collections exist"""
        collections = self.client.get_collections().collections
        existing_names = [col.name for col in collections]
        
        if CONVERSATION_COLLECTION not in existing_names:
            self.client.create_collection(
                collection_name=CONVERSATION_COLLECTION,
                vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE)
            )
            print(f"Created collection: {CONVERSATION_COLLECTION}")
        
        if USER_DATA_COLLECTION not in existing_names:
            self.client.create_collection(
                collection_name=USER_DATA_COLLECTION,
                vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE)
            )
            print(f"Created collection: {USER_DATA_COLLECTION}")
    
    def upsert_conversation_chunks(self, chunks: List[ConversationChunk]) -> bool:
        """Upsert conversation chunks in batch"""
        try:
            points = []
            for chunk in chunks:
                # Ensure ID is a valid UUID
                if not isinstance(chunk.id, str):
                    chunk.id = str(uuid.uuid4())
                    
                # Validate UUID format
                try:
                    uuid.UUID(chunk.id)
                except ValueError:
                    chunk.id = str(uuid.uuid4())
                
                point = PointStruct(
                    id=chunk.id,
                    vector=chunk.embedding,
                    payload={
                        "text": chunk.text,
                        "timestamp": chunk.timestamp.isoformat(),
                        "conversation_id": chunk.conversation_id,
                        "chunk_index": chunk.chunk_index,
                        "user_message": chunk.user_message,
                        "assistant_response": chunk.assistant_response,
                        "topic_keywords": chunk.topic_keywords,
                        "date": chunk.timestamp.date().isoformat(),
                        "chunk_id": chunk.id  # Store original chunk reference
                    }
                )
                points.append(point)
            
            # Batch upsert for better performance
            for i in range(0, len(points), BATCH_SIZE):
                batch = points[i:i + BATCH_SIZE]
                self.client.upsert(
                    collection_name=CONVERSATION_COLLECTION,
                    points=batch
                )
            
            print(f"✅ Successfully stored {len(points)} chunks in Qdrant")
            return True
        except Exception as e:
            print(f"Error upserting chunks: {e}")
            # Print more detailed error info
            if hasattr(e, 'response') and hasattr(e.response, 'content'):
                print(f"Raw response content:\n{e.response.content}")
            return False
    
    def search_conversations(self, query: str, limit: int = 10, date_filter: Optional[str] = None) -> List[Dict]:
        """Search conversations by semantic similarity"""
        try:
            # Generate query embedding
            embedder = FastEmbeddingGenerator()
            query_embedding = embedder.generate_single_embedding(query)
            
            # Build filter if date specified
            search_filter = None
            if date_filter:
                search_filter = Filter(
                    must=[
                        FieldCondition(
                            key="date",
                            match={"value": date_filter}
                        )
                    ]
                )
            
            # Search
            results = self.client.search(
                collection_name=CONVERSATION_COLLECTION,
                query_vector=query_embedding,
                limit=limit,
                query_filter=search_filter,
                with_payload=True,
                score_threshold=0.3  # Minimum similarity threshold
            )
            
            return [
                {
                    "text": result.payload["text"],
                    "score": result.score,
                    "timestamp": result.payload["timestamp"],
                    "conversation_id": result.payload["conversation_id"],
                    "user_message": result.payload["user_message"],
                    "assistant_response": result.payload["assistant_response"],
                    "keywords": result.payload["topic_keywords"]
                }
                for result in results
            ]
        except Exception as e:
            print(f"Error searching conversations: {e}")
            return []
    
    def get_conversation_history(self, days_back: int = 7) -> List[Dict]:
        """Get recent conversation history"""
        try:
            from datetime import timedelta
            cutoff_date = (datetime.now(timezone.utc) - timedelta(days=days_back)).date().isoformat()
            
            # Use scroll to get all recent conversations
            results, _ = self.client.scroll(
                collection_name=CONVERSATION_COLLECTION,
                limit=1000,
                with_payload=True,
                scroll_filter=Filter(
                    must=[
                        FieldCondition(
                            key="date",
                            range={"gte": cutoff_date}
                        )
                    ]
                )
            )
            
            return [
                {
                    "text": result.payload["text"],
                    "timestamp": result.payload["timestamp"],
                    "conversation_id": result.payload["conversation_id"],
                    "user_message": result.payload["user_message"],
                    "assistant_response": result.payload["assistant_response"]
                }
                for result in results
            ]
        except Exception as e:
            print(f"Error getting conversation history: {e}")
            return []

class ConversationIngestionPipeline:
    def __init__(self):
        self.qdrant_manager = QdrantManager()
        self.embedder = FastEmbeddingGenerator()
        self.chunker = ConversationChunker()
        self.executor = ThreadPoolExecutor(max_workers=4)
        self.processing_lock = threading.Lock()
        
        # OpenAI for summarization
        openai_api_key = os.getenv("OPENAI_API_KEY")
        if not openai_api_key:
            print("⚠️  Warning: OPENAI_API_KEY not found. Memory summaries will be limited.")
            self.openai_client = None
        else:
            self.openai_client = OpenAI(api_key=openai_api_key)
        
        print("Ingestion Pipeline initialized successfully!")
    
    def ingest_conversation_exchange(self, user_message: str, assistant_response: str, 
                                   conversation_id: Optional[str] = None) -> bool:
        """Ingest a single conversation exchange (user + assistant)"""
        try:
            # Generate conversation ID if not provided
            if not conversation_id:
                conversation_id = str(uuid.uuid4())
            
            # Metadata
            metadata = {
                'conversation_id': conversation_id,
                'timestamp': datetime.now(timezone.utc)
            }
            
            # Chunk the conversation
            chunk_data_list = self.chunker.chunk_conversation(
                user_message, assistant_response, metadata
            )
            
            # Convert to ConversationChunk objects
            chunks = []
            texts_for_embedding = []
            
            for chunk_data in chunk_data_list:
                # Create a proper UUID for each chunk
                chunk_id = str(uuid.uuid4())
                
                chunk = ConversationChunk(
                    id=chunk_id,
                    text=chunk_data['text'],
                    timestamp=chunk_data['timestamp'],
                    conversation_id=chunk_data['conversation_id'],
                    chunk_index=chunk_data['chunk_index'],
                    user_message=chunk_data['user_message'],
                    assistant_response=chunk_data['assistant_response'],
                    topic_keywords=chunk_data['topic_keywords']
                )
                
                chunks.append(chunk)
                texts_for_embedding.append(chunk.text)
            
            # Generate embeddings in batch
            embeddings = self.embedder.generate_embeddings(texts_for_embedding)
            
            # Assign embeddings to chunks
            for chunk, embedding in zip(chunks, embeddings):
                chunk.embedding = embedding
            
            # Store in Qdrant
            success = self.qdrant_manager.upsert_conversation_chunks(chunks)
            
            if success:
                print(f"✅ Ingested conversation exchange with {len(chunks)} chunks")
                return True
            else:
                print("❌ Failed to ingest conversation exchange")
                return False
                
        except Exception as e:
            print(f"Error in ingestion pipeline: {e}")
            return False
    
    def search_memory(self, query: str, days_back: Optional[int] = None, limit: int = 5) -> Dict[str, Any]:
        """Search conversation memory for specific topics"""
        try:
            # If days_back specified, create date filter
            date_filter = None
            if days_back:
                from datetime import timedelta
                target_date = (datetime.now(timezone.utc) - timedelta(days=days_back)).date().isoformat()
                date_filter = target_date
            
            # Search conversations
            results = self.qdrant_manager.search_conversations(
                query=query,
                limit=limit,
                date_filter=date_filter
            )
            
            if not results:
                return {
                    "found": False,
                    "message": f"No conversations found about '{query}'",
                    "results": []
                }
            
            # Generate summary of findings
            summary = self._generate_memory_summary(query, results)
            
            return {
                "found": True,
                "message": f"Found {len(results)} relevant conversations about '{query}'",
                "summary": summary,
                "results": results[:3],  # Return top 3 most relevant
                "total_found": len(results)
            }
            
        except Exception as e:
            print(f"Error searching memory: {e}")
            return {
                "found": False,
                "message": f"Error searching for '{query}': {str(e)}",
                "results": []
            }
    
    def _generate_memory_summary(self, query: str, results: List[Dict]) -> str:
        """Generate a summary of found memories"""
        try:
            if not self.openai_client:
                # Fallback summary without OpenAI
                return f"Found {len(results)} conversations about {query}. Most relevant: {results[0]['user_message'][:100]}..."
            
            # Combine top results for summarization
            combined_text = "\n\n".join([
                f"Conversation {i+1} (Score: {result['score']:.2f}):\nUser: {result['user_message']}\nAssistant: {result['assistant_response']}"
                for i, result in enumerate(results[:3])
            ])
            
            prompt = f"""Based on these conversation excerpts about '{query}', provide a brief summary of what we discussed:

{combined_text}

Summary:"""
            
            response = self.openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=200,
                temperature=0.3
            )
            
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            print(f"Error generating summary: {e}")
            # Fallback summary
            return f"Found {len(results)} conversations about {query}. Most relevant: {results[0]['user_message'][:100]}..."
    
    def get_recent_topics(self, days: int = 7) -> List[str]:
        """Get recently discussed topics"""
        try:
            history = self.qdrant_manager.get_conversation_history(days_back=days)
            
            # Extract and count keywords
            keyword_counts = {}
            for conv in history:
                if 'keywords' in conv:
                    for keyword in conv['keywords']:
                        keyword_counts[keyword] = keyword_counts.get(keyword, 0) + 1
            
            # Return top 10 most frequent topics
            sorted_topics = sorted(keyword_counts.items(), key=lambda x: x[1], reverse=True)
            return [topic[0] for topic in sorted_topics[:10]]
            
        except Exception as e:
            print(f"Error getting recent topics: {e}")
            return []
    
    def cleanup_old_conversations(self, days_to_keep: int = 30):
        """Clean up conversations older than specified days"""
        try:
            from datetime import timedelta
            cutoff_date = (datetime.now(timezone.utc) - timedelta(days=days_to_keep)).date().isoformat()
            
            # This would require implementing deletion in Qdrant
            # For now, we'll just log the intent
            print(f"Would clean up conversations older than {cutoff_date}")
            
        except Exception as e:
            print(f"Error in cleanup: {e}")

# Example usage and testing functions
def test_pipeline():
    """Test the ingestion pipeline"""
    pipeline = ConversationIngestionPipeline()
    
    # Test conversation
    user_msg = "Hi JARVIS, how's the weather today?"
    assistant_msg = "Hello Prashanth! The weather looks great today - sunny with mild temperatures. Perfect for a walk outside. How are you feeling today?"
    
    # Ingest
    success = pipeline.ingest_conversation_exchange(user_msg, assistant_msg)
    print(f"Ingestion success: {success}")
    
    # Test search
    time.sleep(2)  # Wait for indexing
    results = pipeline.search_memory("weather")
    print(f"Search results: {json.dumps(results, indent=2)}")

if __name__ == "__main__":
    # Test the pipeline
    test_pipeline()