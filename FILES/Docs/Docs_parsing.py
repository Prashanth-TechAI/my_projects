import os
import re
import time
import random
import logging
import tempfile
import numpy as np
import streamlit as st
from typing import List
import concurrent.futures
from dotenv import load_dotenv
from dataclasses import dataclass
from typing import Any, Dict, List
from llama_index.llms.openai import OpenAI
from llama_index.core.response import Response
from llama_index.core.bridge.pydantic import Field
from llama_index.core import SimpleDirectoryReader
from llama_index.core.ingestion import IngestionPipeline
from llama_index.embeddings.openai import OpenAIEmbedding
from llama_index.core.node_parser import TokenTextSplitter
from llama_index.core.schema import NodeWithScore, TextNode
from llama_index.core.query_engine import CustomQueryEngine
from llama_index.core import SimpleDirectoryReader, Settings, Document
from sklearn.metrics.pairwise import cosine_similarity

load_dotenv()

logging.basicConfig( level=logging.INFO,format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",datefmt="%Y-%m-%d %H:%M:%S",)
logger = logging.getLogger(__name__)

# Configuration:
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-3.5-turbo")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-ada-002")
SIMILARITY_TOP_K = int(os.getenv("SIMILARITY_TOP_K", 3))

#control tokens:
_RETRIEVAL_TOKENS = ["[No Retrieval]", "[Retrieval]"]
_RELEVANCE_TOKENS = ["[Irrelevant]", "[Relevant]"]
_GROUND_TOKENS = ["[Supported]", "[Partially supported]", "[No support]"]
_UTILITY_TOKENS = ["[Utility:1]", "[Utility:2]", "[Utility:3]", "[Utility:4]", "[Utility:5]"]
_CTRL_TOKENS = _RELEVANCE_TOKENS + _RETRIEVAL_TOKENS + _GROUND_TOKENS + _UTILITY_TOKENS

# Prompts
RETRIEVAL_PROMPT = """You are an AI assistant. Determine if you need to retrieve additional information for docs to answer this question.
Question: {query_str}
You must respond with EXACTLY one of these tokens:
- [No Retrieval] - if you can answer without additional context
- [Retrieval] - if you need to search for specific information from documents
Response format: token
Decision:"""

RELEVANCE_PROMPT = """Evaluate if this document content is relevant to answering the question.
Question: {query_str}
Document Content: {context_str}
You must respond with EXACTLY one of these tokens:
- [Relevant] - if the content helps answer the question
- [Irrelevant] - if the content does not help answer the question
Response format: token
Evaluation:"""

GENERATION_WITH_RETRIEVAL_PROMPT = """You are an AI assistant. Answer the question using the provided context and evaluate your response.
Context: {context_str}
Question: {query_str}
Provide your answer followed by these evaluations:
1. RELEVANCE: Is the context relevant to the question?
   - [Relevant] if context helps answer the question
   - [Irrelevant] if context doesn't help
2. SUPPORT: How well is your answer supported by the context?
   - [Fully supported] if context completely supports your answer
   - [Partially supported] if context partially supports your answer  
   - [No support] if context doesn't support or contradicts your answer
3. UTILITY: How useful is your answer? Rate from 1-5:
   - [Utility:1] - Not useful at all
   - [Utility:2] - Slightly useful
   - [Utility:3] - Moderately useful
   - [Utility:4] - Very useful
   - [Utility:5] - Extremely useful

Format your response as:
[Your answer here]

[Relevant] or [Irrelevant]
[Fully supported] or [Partially supported] or [No support]
[Utility:X] where X is 1-5

Answer:"""

GENERATION_WITHOUT_RETRIEVAL_PROMPT = """You are an AI assistant, a friendly AI.  

- For greetings or small talk (e.g. “Hi!”, “How are you?”), reply courteously and briefly.  
- You have **no** knowledge beyond the uploaded files.  
- When referencing documents, cite page numbers or filenames. 
-dont use your knowledge to answer questions. 
- If asked anything outside greetings or your uploaded docs, say: “I’m sorry, but that information isn’t in my documents.”
Question: {query_str}
Provide a clear, comprehensive answer.
Answer:"""

@dataclass
class DocumentChunk:
    """Represents a document chunk with embeddings."""
    text: str
    embedding: np.ndarray
    metadata: Dict[str, Any]
    chunk_id: str

@dataclass  
class SelfRAGSegment:
    """Represents a generated segment with control tokens."""
    text: str
    relevance_score: float
    support_score: float
    utility_score: float
    final_score: float
    passage_id: int

class SessionVectorStore:
    """In-memory Vector Store for Session-based Document Storage."""
    
    def __init__(self, embed_model):
        self.embed_model = embed_model
        self.chunks: List[DocumentChunk] = []
        self.chunk_counter = 0
        self.batch_size = 200
    
    def add_documents(self, documents: List[Document]):
        """Add Documents to the In-Memory Store with Batch Processing."""
        logger.info(f"Adding {len(documents)} documents to session store with batch size {self.batch_size}")
        
        for i in range(0, len(documents), self.batch_size):
            batch = documents[i : i + self.batch_size]
            batch_texts = [doc.text for doc in batch]
            
            try:
                batch_embeddings = self.embed_model.get_text_embedding_batch(batch_texts)
            except InvalidRequestError as e:
                st.error(
                    "One or more uploaded documents appear invalid or too large to embed. "
                    "Please check the file(s) and try again."
                )
                logger.error(f"Embedding batch failed due to invalid input: {e}")
                return
            except OpenAIError as e:
                st.error("Embedding service temporarily unavailable—please try again later.")
                logger.error(f"Embedding batch failed with OpenAIError: {e}")
                return
            
            for doc, embedding in zip(batch, batch_embeddings):
                chunk = DocumentChunk(
                    text=doc.text,
                    embedding=np.array(embedding),
                    metadata=doc.metadata or {},
                    chunk_id=f"chunk_{self.chunk_counter}"
                )
                self.chunks.append(chunk)
                self.chunk_counter += 1
            
            logger.info(f"Processed batch {i//self.batch_size + 1}, total chunks: {len(self.chunks)}")
        logger.info(f"Total chunks in session store: {len(self.chunks)}")
    
    def similarity_search(self, query: str, top_k: int = 3) -> List[NodeWithScore]:
        """Perform similarity search on stored chunks."""
        if not self.chunks:
            return []
        
        query_embedding = np.array(self.embed_model.get_text_embedding(query))
        
        similarities = []
        for chunk in self.chunks:
            similarity = cosine_similarity(
                query_embedding.reshape(1, -1),
                chunk.embedding.reshape(1, -1)
            )[0][0]
            similarities.append((chunk, similarity))
        
        similarities.sort(key=lambda x: x[1], reverse=True)
        top_chunks = similarities[:top_k]
        
        results = []
        for chunk, score in top_chunks:
            node = TextNode(
                text=chunk.text,
                id_=chunk.chunk_id,
                metadata=chunk.metadata
            )
            results.append(NodeWithScore(node=node, score=score))
        
        return results
    
    def clear(self):
        """Clear all stored chunks."""
        self.chunks.clear()
        self.chunk_counter = 0
        logger.info("Session store cleared")

class SessionRetriever:
    """Custom retriever for session-based vector store."""
    
    def __init__(self, vector_store: SessionVectorStore, similarity_top_k: int = 3):
        self.vector_store = vector_store
        self.similarity_top_k = similarity_top_k
    
    def retrieve(self, query_str: str) -> List[NodeWithScore]:
        """Retrieve relevant documents."""
        return self.vector_store.similarity_search(query_str, self.similarity_top_k)

class SessionQueryEngine(CustomQueryEngine):
    """Custom query engine for session-based RAG."""
    
    retriever: Any = Field(description="Document retriever")
    llm: Any = Field(description="Language model")
    
    def __init__(self, retriever, llm, **kwargs):
        super().__init__(retriever=retriever, llm=llm, **kwargs)
        self._current_query: str = ""
    
    def _llm_complete(self, prompt: str) -> str:
        """Complete prompt using LLM."""
        response = self.llm.complete(prompt)
        return response.text
    
    def _determine_retrieval_need(self, query_str: str) -> bool:
        """Determine if retrieval is needed."""
        prompt = RETRIEVAL_PROMPT.format(query_str=query_str)
        resp = self._llm_complete(prompt)
        return "[Retrieval]" in resp
    
    def _extract_relevance_score(self, text: str) -> float:
        """Extract relevance score from response."""
        return 1.0 if "[Relevant]" in text else 0.0
    
    def _extract_support_score(self, text: str) -> float:
        """Extract support score from response."""
        if "[Fully supported]" in text or "[Supported]" in text:
            return 1.0
        if "[Partially supported]" in text:
            return 0.5
        return 0.0
    
    def _extract_utility_score(self, text: str) -> float:
        """Extract utility score from response."""
        for i in range(5, 0, -1):
            if f"[Utility:{i}]" in text:
                return (i - 1) / 4.0
        return 0.5
    
    def _calculate_final_score(self, rel: float, sup: float, uti: float) -> float:
        """Calculate final score for a segment."""
        base = 0.5 * rel + 0.3 * sup + 0.2 * uti
        var = (random.random() - 0.5) * 0.1
        return max(0.0, min(1.0, base + var))
    
    def _clean_answer_text(self, text: str) -> str:
        """Clean control tokens from answer text."""
        for tok in _CTRL_TOKENS:
            text = text.replace(tok, "")
        
        text = text.replace("</s>", "").replace("<|endoftext|>", "")
        text = re.sub(r'\s+', ' ', text).strip()
        text = re.sub(r'\[.*?\]', '', text)
        
        return text.strip()
    
    def _process_single_passage(self, passage_id: int, passage: str) -> SelfRAGSegment:
        """Process a single passage and generate response."""
        prompt = GENERATION_WITH_RETRIEVAL_PROMPT.format(
            context_str=passage, 
            query_str=self._current_query
        )
        response = self._llm_complete(prompt)
        rel_score = self._extract_relevance_score(response)
        sup_score = self._extract_support_score(response)
        uti_score = self._extract_utility_score(response)
        final_score = self._calculate_final_score(rel_score, sup_score, uti_score)
        clean_text = self._clean_answer_text(response)
        logger.info(f"Passage {passage_id+1}: Final score={final_score:.2f}")
        
        return SelfRAGSegment(
            text=clean_text,
            relevance_score=rel_score,
            support_score=sup_score,
            utility_score=uti_score,
            final_score=final_score,
            passage_id=passage_id
        )
    
    def _generate_segments_with_retrieval(self, query_str: str, passages: List[str]) -> List[SelfRAGSegment]:
        """Generate segments from retrieved passages."""
        logger.info(f"Generating {len(passages)} segments")
        self._current_query = query_str
        segments: List[SelfRAGSegment] = []
        
        max_workers = min(len(passages), 3)
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {
                executor.submit(self._process_single_passage, pid, p): pid
                for pid, p in enumerate(passages)
            }
            
            for future in concurrent.futures.as_completed(futures):
                seg = future.result()
                if seg:
                    segments.append(seg)
        
        logger.info(f"Generated {len(segments)} segments")
        return segments
    
    def _generate_segment_without_retrieval(self, query_str: str) -> SelfRAGSegment:
        """Generate response without retrieval."""
        prompt = GENERATION_WITHOUT_RETRIEVAL_PROMPT.format(query_str=query_str)
        response = self._llm_complete(prompt)
        
        clean_text = self._clean_answer_text(response)
        
        return SelfRAGSegment(
            text=clean_text,
            relevance_score=1.0,
            support_score=0.7,
            utility_score=0.6,
            final_score=0.7,
            passage_id=-1
        )
    
    def _select_best_segment(self, segments: List[SelfRAGSegment]) -> SelfRAGSegment:
        """Select the best segment based on scores."""
        if not segments:
            return None
        return max(segments, key=lambda s: s.final_score)
    
    def custom_query(self, query_str: str) -> Response:
        """Execute custom query with Self-RAG approach."""
        logger.info(f"Processing query: {query_str}")
        
        needs_retrieval = self._determine_retrieval_need(query_str)
        
        if not needs_retrieval:
            logger.info("No retrieval needed, generating direct response")
            segment = self._generate_segment_without_retrieval(query_str)
            return Response(response=segment.text, source_nodes=[])
        
        retrieved_docs = self.retriever.retrieve(query_str)
        passages = [doc.node.text for doc in retrieved_docs] if retrieved_docs else []
        
        if not passages:
            logger.info("No relevant documents found, generating direct response")
            segment = self._generate_segment_without_retrieval(query_str)
            return Response(response=segment.text, source_nodes=[])
        
        segments = self._generate_segments_with_retrieval(query_str, passages)
        best_segment = self._select_best_segment(segments)
        
        if not best_segment:
            logger.info("No valid segments generated, falling back to direct response")
            segment = self._generate_segment_without_retrieval(query_str)
            return Response(response=segment.text, source_nodes=[])
        
        source_nodes = []
        if best_segment.passage_id >= 0 and best_segment.passage_id < len(retrieved_docs):
            source_nodes = [retrieved_docs[best_segment.passage_id]]
        
        return Response(response=best_segment.text, source_nodes=source_nodes)

def process_uploaded_files(uploaded_files) -> List[Document]:
    """Process uploaded files and return documents."""
    documents = []
    
    for uploaded_file in uploaded_files:
        with tempfile.NamedTemporaryFile(delete=False, suffix=f".{uploaded_file.name.split('.')[-1]}") as tmp_file:
            tmp_file.write(uploaded_file.getvalue())
            tmp_file_path = tmp_file.name
        
        try:
            reader = SimpleDirectoryReader(input_files=[tmp_file_path])
            file_documents = reader.load_data()
            
            for doc in file_documents:
                if not hasattr(doc, 'metadata'):
                    doc.metadata = {}
                doc.metadata['source'] = uploaded_file.name
                doc.metadata['uploaded'] = True
                doc.metadata['upload_time'] = time.time()
            
            documents.extend(file_documents)
            logger.info(f"Successfully processed: {uploaded_file.name}")
            
        except Exception as e:
            logger.error(f"Error processing file {uploaded_file.name}: {str(e)}")
            st.error(f"Error processing file {uploaded_file.name}: {str(e)}")
        finally:
            if os.path.exists(tmp_file_path):
                os.unlink(tmp_file_path)
    
    return documents

def chunk_documents(documents: List[Document]) -> List[Document]:
    """Chunk documents for better retrieval."""
    splitter = TokenTextSplitter(chunk_size=512, chunk_overlap=50)
    pipeline = IngestionPipeline(transformations=[splitter])
    chunked_documents = pipeline.run(documents=documents)
    
    for doc in chunked_documents:
        if hasattr(doc, 'metadata'):
            cleaned = {}
            if 'page_label' in doc.metadata:
                cleaned['page'] = doc.metadata['page_label']
            if 'source' in doc.metadata:
                cleaned['source'] = doc.metadata['source']
            if 'uploaded' in doc.metadata:
                cleaned['uploaded'] = doc.metadata['uploaded']
            if 'upload_time' in doc.metadata:
                cleaned['upload_time'] = doc.metadata['upload_time']
            doc.metadata = cleaned
    
    return chunked_documents

def setup_llm_and_embeddings():
    """Setup LLM and embedding models."""
    llm = OpenAI(model=LLM_MODEL, api_key=OPENAI_API_KEY)
    embed_model = OpenAIEmbedding(model=EMBEDDING_MODEL, api_key=OPENAI_API_KEY)
    Settings.llm = llm
    Settings.embed_model = embed_model
    logger.info("LLM and embeddings setup complete")
    return llm, embed_model

def initialize_session_system():
    """Initialize the session-based RAG system."""
    try:
        llm, embed_model = setup_llm_and_embeddings()
        vector_store = SessionVectorStore(embed_model)
        retriever = SessionRetriever(vector_store, SIMILARITY_TOP_K)
        query_engine = SessionQueryEngine(retriever, llm)
        
        logger.info("Session-based RAG system initialized successfully")
        return query_engine, vector_store, llm
    except Exception as e:
        logger.exception("Error initializing session system")
        st.error(f"Error initializing system: {e}")
        return None, None, None

def process_query(query_engine, question: str):
    """Process a query and return response."""
    start_time = time.time()
    response = query_engine.query(question)
    answer_text = str(response)
    latency = time.time() - start_time
    
    return answer_text, latency

def main():
    st.title("Document Parsing with Self-RAG")
    if 'system_initialized' not in st.session_state:
        query_engine, vector_store, llm = initialize_session_system()
        st.session_state.system_initialized = True
        st.session_state.query_engine = query_engine
        st.session_state.vector_store = vector_store
        st.session_state.llm = llm
        st.session_state.documents_loaded = False
        st.session_state.messages = []
    else:
        query_engine = st.session_state.query_engine
        vector_store = st.session_state.vector_store
        llm = st.session_state.llm
    
    uploaded_files = st.file_uploader(
        "Upload documents",
        type=['pdf', 'txt', 'csv', 'docx'],
        accept_multiple_files=True
    )
    
    if uploaded_files:
        if not st.session_state.get('current_files') or st.session_state.get('current_files') != [f.name for f in uploaded_files]:
            st.session_state.current_files = [f.name for f in uploaded_files]
            
            with st.spinner("Processing files..."):
                try:
                    vector_store.clear()
                    
                    documents = process_uploaded_files(uploaded_files)
                    if documents:
                        chunked_documents = chunk_documents(documents)
                        vector_store.add_documents(chunked_documents)
                        st.session_state.documents_loaded = True
                        st.success(f"Processed")
                        
                        st.session_state.messages = []
                        
                except Exception as e:
                    st.error(f"Error: {str(e)}")
    
    if st.session_state.get('documents_loaded', False):
        pass
    else:
        return
    
    for message in st.session_state.messages:
        if message["role"] == "user":
            st.write(f"**You:** {message['content']}")
        else:
            st.write(f"**Assistant:** {message['content']}")
    
    if prompt := st.chat_input("Ask about your documents"):
        st.session_state.messages.append({"role": "user", "content": prompt})
        st.write(f"**You:** {prompt}")
        
        with st.spinner("Thinking..."):
            try:
                answer, latency = process_query(query_engine, prompt)
                st.write(f"**Assistant:** {answer}")
                st.session_state.messages.append({"role": "assistant", "content": answer})
            except Exception as e:
                error_msg = f"Error: {str(e)}"
                st.write(f"**Assistant:** {error_msg}")
                st.session_state.messages.append({"role": "assistant", "content": error_msg})
    
    if st.button("Clear Chat"):
        st.session_state.messages = []
        st.rerun()

if __name__ == "__main__":
    main()