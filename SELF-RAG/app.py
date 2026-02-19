import os
import re
import json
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
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-ada-002")
SIMILARITY_TOP_K = int(os.getenv("SIMILARITY_TOP_K", 3))

if not OPENAI_API_KEY:
    st.error("OpenAI API key not found!")
    st.stop()
    
# Control Tokens
RETRIEVAL_TOKENS = ["[No Retrieval]", "[Retrieval]"]
RELEVANCE_TOKENS = ["[Irrelevant]", "[Relevant]"]
GROUND_TOKENS = ["[Supported]", "[Partially supported]", "[No support]"]
UTILITY_TOKENS = ["[Utility:1]", "[Utility:2]", "[Utility:3]", "[Utility:4]", "[Utility:5]"]
CTRL_TOKENS = RELEVANCE_TOKENS + RETRIEVAL_TOKENS + GROUND_TOKENS + UTILITY_TOKENS

# Prompts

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

GENERATION_WITHOUT_RETRIEVAL_PROMPT = """You are a legal‑document assistant.

- If the question is general small talk (e.g. “Hi”, “Hello”), respond briefly and politely.
- You cannot answer questions unrelated to the uploaded legal documents.
- If a question is not related to the documents and not small talk, reply:
  "I’m sorry, but that information isn’t in my documents."
  
Question: {query_str}
Provide a clear, comprehensive answer.
Answer:"""


#Docs Validation:
def classify_document(text: str, llm) -> bool:
    snippet = text if len(text) < 24000 else text[:24000]
    prompt = (
        "You are a document‑validation agent for legal/court matters.\n"
        "You have a validate data whether it is releated to US legal court laws data"
        "Classify the following as “Legal” or “Not legal”.\n"
        "Only reply with JSON: {\"label\":\"Legal\"} or {\"label\":\"Not legal\"}.\n\n"
        "Document:\n\"\"\"\n" + snippet + "\n\"\"\""
    )
    try:
        resp = llm.complete(prompt)
        label = json.loads(resp.text.strip())["label"].lower()
        return label == "legal"
    except Exception:
        kws = ["court", "plaintiff", "judgment", "statute", "affidavit", "litigation", "defendant", "legal", "lawsuit", "jurisdiction", "evidence"]
        return any(k in snippet.lower() for k in kws)

@dataclass
class DocumentChunk:
    """Represents a Document Chunk with Embeddings."""
    text: str
    embedding: np.ndarray
    metadata: Dict[str, Any]
    chunk_id: str

@dataclass  
class SelfRAGSegment:
    """Represents a Generated Segment with Control Tokens."""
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
            batch = documents[i:i + self.batch_size]
            batch_texts = [doc.text for doc in batch]
            try:
                batch_embeddings = self.embed_model.get_text_embedding_batch(batch_texts)
            except Exception as e:
                logger.error(f"Error generating embeddings for batch {i//self.batch_size + 1}: {str(e)}")
                continue
            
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
        """Perform Similarity Search on Stored Chunks."""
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
        """Clear all Stored Chunks."""
        self.chunks.clear()
        self.chunk_counter = 0
        logger.info("Session store cleared")

class SessionRetriever:
    """Custom Retriever for Session-based Vector Store."""
    
    def __init__(self, vector_store: SessionVectorStore, similarity_top_k: int = 3):
        self.vector_store = vector_store
        self.similarity_top_k = similarity_top_k
    
    def retrieve(self, query_str: str) -> List[NodeWithScore]:
        """Retrieve Relevant Documents."""
        return self.vector_store.similarity_search(query_str, self.similarity_top_k)

class SessionQueryEngine(CustomQueryEngine):
    """Custom Query Engine for Session-based RAG."""
    
    retriever: Any = Field(description="Document retriever")
    llm: Any = Field(description="Language model")
    similarity_threshold: float = Field(default=0.3, description="Similarity threshold for retrieval decision")

    def __init__(self, retriever, llm, similarity_threshold=3, **kwargs):
        super().__init__(
            retriever=retriever, 
            llm=llm, 
            similarity_threshold=similarity_threshold, 
            **kwargs
        )
        self._current_query: str = ""
    
    def _llm_complete(self, prompt: str, history: List[Dict[str, str]] = None) -> str:
        history_text = ""
        if history:
            for msg in history:
                role = "User" if msg["role"] == "user" else "Assistant"
                history_text += f"{role}: {msg['content']}\n"

        full_prompt = f"{history_text.strip()}\n\n{prompt}"
        response = self.llm.complete(full_prompt)
        return response.text
    
    def is_small_talk(self, query: str) -> bool:
        greetings = [
            "hi", "hello", "hey", "helloo", "hellooo", "hi there", "hiya",
            "good morning", "good afternoon", "good evening", "morning",
            "good day", "greetings", "yo", "how are you", "how're you", "how are you doing",
            "how's it going", "how's everything", "how are things", "how have you been",
            "how've you been", "what's up", "what is up", "what's new", "what's happening",
            "howdy", "long time no see", "nice to meet you", "pleased to meet you",
            "good to see you", "it's good seeing you", "nice to see you"
        ]
        text = query.lower().strip()
        return any(greet in text for greet in greetings)

    def _determine_retrieval_need(self, query_str: str) -> bool:
        """Determine if Retrieval is Needed."""
        if not self.retriever.vector_store.chunks:
            return False
        
        query_embedding = np.array(self.retriever.vector_store.embed_model.get_text_embedding(query_str))
        max_similarity = 0.0
        for chunk in self.retriever.vector_store.chunks:
            similarity = cosine_similarity(
                query_embedding.reshape(1, -1),
                chunk.embedding.reshape(1, -1)
            )[0][0]
            max_similarity = max(max_similarity, similarity)
        
        similarity_threshold = 0.3
        needs_retrieval = max_similarity >= similarity_threshold
        logger.info(f"Query similarity: {max_similarity:.3f}, threshold: {similarity_threshold}, needs_retrieval: {needs_retrieval}")
        
        return needs_retrieval

    
    def _extract_relevance_score(self, text: str) -> float:
        """Extract Relevance Score from Response."""
        return 1.0 if "[Relevant]" in text else 0.0
    
    def _extract_support_score(self, text: str) -> float:
        """Extract Support Score from Response."""
        if "[Fully supported]" in text or "[Supported]" in text:
            return 1.0
        if "[Partially supported]" in text:
            return 0.5
        return 0.0
    
    def _extract_utility_score(self, text: str) -> float:
        """Extract Utility Score from Response."""
        for i in range(5, 0, -1):
            if f"[Utility:{i}]" in text:
                return (i - 1) / 4.0
        return 0.5
    
    def _calculate_final_score(self, rel: float, sup: float, uti: float) -> float:
        """Calculate Final Score for a Segment."""
        base = 0.5 * rel + 0.3 * sup + 0.2 * uti
        var = (random.random() - 0.5) * 0.1
        return max(0.0, min(1.0, base + var))
    
    def _clean_answer_text(self, text: str) -> str:
        """Clean Control Tokens from Answer Text."""
        for tok in CTRL_TOKENS:
            text = text.replace(tok, "")
        
        text = text.replace("</s>", "").replace("<|endoftext|>", "")
        text = re.sub(r'\s+', ' ', text).strip()
        text = re.sub(r'\[.*?\]', '', text)
        
        return text.strip()
    
    def _process_single_passage(self, passage_id: int, passage: str, history: List[Dict[str, str]]) -> SelfRAGSegment:
        """Process a Single Passage and Generate Response."""
        prompt = GENERATION_WITH_RETRIEVAL_PROMPT.format(
            context_str=passage, 
            query_str=self._current_query
        )
        response = self._llm_complete(prompt, history)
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
    
    def _generate_segments_with_retrieval(self, query_str: str, passages: List[str], history: List[Dict[str, str]]) -> List[SelfRAGSegment]:
        """Generate Segments from Retrieved Passages."""
        logger.info(f"Generating {len(passages)} segments")
        self._current_query = query_str
        segments: List[SelfRAGSegment] = []
        
        max_workers = min(len(passages), 3)
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {
                executor.submit(self._process_single_passage, pid, p, history): pid
                for pid, p in enumerate(passages)
            }
            
            for future in concurrent.futures.as_completed(futures):
                seg = future.result()
                if seg:
                    segments.append(seg)
        
        logger.info(f"Generated {len(segments)} segments")
        return segments
    
    def _generate_segment_without_retrieval(self, query_str: str, history: List[Dict[str, str]]) -> SelfRAGSegment:
        """Generate Response without Retrieval."""
        prompt = GENERATION_WITHOUT_RETRIEVAL_PROMPT.format(query_str=query_str)
        response = self._llm_complete(prompt, history)
        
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
        """Select the Best Segment based on Scores."""
        if not segments:
            return None
        return max(segments, key=lambda s: s.final_score)
    
    def check_document_intent_with_llm(self, query_str: str) -> dict:
        doc_context = "No documents loaded"
        if self.retriever.vector_store.chunks:
            sources = set()
            for chunk in self.retriever.vector_store.chunks:
                if 'source' in chunk.metadata:
                    sources.add(chunk.metadata['source'])
            doc_context = f"Documents loaded: {', '.join(sources) if sources else 'Unknown files'}"
        
        prompt = f"""You are an intelligent query analyzer. {doc_context}

        User Query: "{query_str}"

        Is this query asking about the uploaded documents/content? Should we retrieve document content to answer this query?
        Examples:
        - "What content do you have?" → YES
        - "Give me overview of docs" → YES  
        - "What's the weather today?" → NO
        - "How are you?" → NO
        - "Summarize the legal cases" → YES

        Respond with ONLY this JSON format:
        {{"is_document_query": true, "should_retrieve": true}} or {{"is_document_query": false, "should_retrieve": false}}"""

        try:
            response = self.llm.complete(prompt)
            result = json.loads(response.text.strip())
            logger.info(f"LLM Intent Analysis: {result}")
            return result
        except Exception as e:
            logger.error(f"Error in LLM intent analysis: {e}")
            return {"is_document_query": False, "should_retrieve": False}

    def custom_query(self, query_str: str, history: List[Dict[str, str]] = None) -> Response:

        logger.info(f"Processing query: {query_str}")
        if self.is_small_talk(query_str):
            logger.info("Detected small talk — responding politely")
            response = self._llm_complete(
                f"You are a helpful assistant. Respond to only user's greeting,small chats only, nothing other than that, you should not give answers to the irrelevent content:\nUser: {query_str}"
            )
            return Response(response=response.strip(), source_nodes=[])
        
        needs_retrieval = self._determine_retrieval_need(query_str)
        
        if needs_retrieval:
            logger.info("Cosine similarity indicates retrieval needed")
            retrieved_docs = self.retriever.retrieve(query_str)
            passages = [doc.node.text for doc in retrieved_docs] if retrieved_docs else []
            
            if passages:
                segments = self._generate_segments_with_retrieval(query_str, passages, history)
                best_segment = self._select_best_segment(segments)
                
                if best_segment:
                    source_nodes = []
                    if best_segment.passage_id >= 0 and best_segment.passage_id < len(retrieved_docs):
                        source_nodes = [retrieved_docs[best_segment.passage_id]]
                    return Response(response=best_segment.text, source_nodes=source_nodes)
        
        logger.info("Cosine similarity suggests no retrieval, checking with LLM...")
        intent_analysis = self.check_document_intent_with_llm(query_str)
        
        if intent_analysis.get("should_retrieve", False) and self.retriever.vector_store.chunks:
            logger.info(f"LLM override: Query IS about documents")
            
            retrieved_docs = self.retriever.retrieve(query_str)
            
            if not retrieved_docs:
                logger.info("No similarity matches, sampling documents for overview")
                sample_size = min(3, len(self.retriever.vector_store.chunks))
                sample_chunks = random.sample(self.retriever.vector_store.chunks, sample_size)
                
                retrieved_docs = []
                for chunk in sample_chunks:
                    node = TextNode(
                        text=chunk.text,
                        id_=chunk.chunk_id,
                        metadata=chunk.metadata
                    )
                    retrieved_docs.append(NodeWithScore(node=node, score=0.1))
            
            if retrieved_docs:
                passages = [doc.node.text for doc in retrieved_docs]
                segments = self._generate_segments_with_retrieval(query_str, passages, history)
                best_segment = self._select_best_segment(segments)
                
                if best_segment:
                    source_nodes = []
                    if best_segment.passage_id >= 0 and best_segment.passage_id < len(retrieved_docs):
                        source_nodes = [retrieved_docs[best_segment.passage_id]]
                    return Response(response=best_segment.text, source_nodes=source_nodes)
        
        logger.info("Using fallback response")
        segment = self._generate_segment_without_retrieval(query_str, history)
        return Response(response=segment.text, source_nodes=[])


def process_uploaded_files(uploaded_files) -> List[Document]:
    """Process Uploaded Files and Return Documents."""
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
            logger.info(f"Successfully Processed: {uploaded_file.name}")
            
        except Exception as e:
            logger.exception("Error processing file %s", uploaded_file.name)
            st.error(f"Couldn’t process **{uploaded_file.name}**. Please try another file.")

        finally:
            if os.path.exists(tmp_file_path):
                os.unlink(tmp_file_path)
    
    return documents

def chunk_documents(documents: List[Document]) -> List[Document]:
    """Chunk Documents for Better Retrieval."""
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
    """Setup LLM and Embedding Models."""
    llm = OpenAI(model=LLM_MODEL, api_key=OPENAI_API_KEY)
    embed_model = OpenAIEmbedding(model=EMBEDDING_MODEL, api_key=OPENAI_API_KEY)
    Settings.llm = llm
    Settings.embed_model = embed_model
    logger.info("LLM and Embeddings Setup Complete")
    return llm, embed_model

def initialize_session_system():
    """Initialize the Session-based RAG System."""
    try:
        llm, embed_model = setup_llm_and_embeddings()
        vector_store = SessionVectorStore(embed_model)
        retriever = SessionRetriever(vector_store, SIMILARITY_TOP_K)
        query_engine = SessionQueryEngine(retriever, llm)
        
        logger.info("Session-based RAG System Initialized Successfully")
        return query_engine, vector_store, llm
    except Exception as e:
        logger.exception("Error initializing session system")
        st.error("We couldn’t start the system. Please refresh and try again.")
        return None, None, None

def process_query(query_engine, question: str, history: List[Dict[str, str]]):
    """Process a Query and Return Response."""
    start_time = time.time()
    response = query_engine.custom_query(question, history)
    answer_text = str(response)
    latency = time.time() - start_time
    
    return answer_text, latency


def main():
    st.title("Excalibur - Document Parser")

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
        changed = (
            not st.session_state.get('current_files')
            or st.session_state.current_files != [f.name for f in uploaded_files]
        )
        if changed:
            st.session_state.current_files = [f.name for f in uploaded_files]
            with st.spinner("Processing files..."):
                try:
                    vector_store.clear()

                    documents = process_uploaded_files(uploaded_files)
                    if documents:
                        chunked_documents = chunk_documents(documents)
                        vector_store.add_documents(chunked_documents)
                        legal_found = any(
                            classify_document(doc.text, llm)
                            for doc in documents
                        )
                        if not legal_found:
                            vector_store.clear()
                            st.error("Please upload files related to legal data.")
                            return

                        st.session_state.documents_loaded = True
                        st.success("Processed, you may now ask questions.")
                        st.session_state.messages = []

                except Exception as e:
                    st.error(f"Error: {e}")

    if not st.session_state.get('documents_loaded', False):
        return

    for msg in st.session_state.messages:
        if msg["role"] == "user":
            st.write(f"**You:** {msg['content']}")
        else:
            st.write(f"**Assistant:** {msg['content']}")

    if prompt := st.chat_input("Ask about your documents"):
        st.session_state.messages.append({"role": "user", "content": prompt})
        st.write(f"**You:** {prompt}")

        with st.spinner("Thinking..."):
            try:
                answer, latency = process_query(
                    query_engine,
                    prompt,
                    history=st.session_state.messages
                )
                st.write(f"**Assistant:** {answer}")
                st.session_state.messages.append({"role": "assistant", "content": answer})

            except Exception as e:
                logger.exception("Chat processing failed")
                error_msg = f"Error: {e}"
                st.write(f"**Assistant:** {error_msg}")
                st.session_state.messages.append({"role": "assistant", "content": error_msg})

    if st.button("Clear Chat"):
        st.session_state.messages = []
        st.rerun()

if __name__ == "__main__":
    main()