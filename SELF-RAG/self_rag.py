import os
import logging
import streamlit as st
import time
import uuid
from dotenv import load_dotenv
from dataclasses import dataclass
from typing import Any,List
import re
import random
import concurrent.futures
from typing import List
import mlflow
from llama_index.core import SimpleDirectoryReader, VectorStoreIndex, Settings, StorageContext
from llama_index.core.response import Response
from llama_index.core.query_engine import CustomQueryEngine
from llama_index.core.schema import NodeWithScore, TextNode
from llama_index.core.bridge.pydantic import Field
from llama_index.llms.openai import OpenAI
from llama_index.embeddings.openai import OpenAIEmbedding
from llama_index.vector_stores.qdrant import QdrantVectorStore
from llama_index.core import SimpleDirectoryReader
from llama_index.core.ingestion import IngestionPipeline
from llama_index.core.node_parser import TokenTextSplitter
from qdrant_client import QdrantClient
from ResponseRelevency import ResponseRelevancyTester

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# Configuration
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
LLM_MODEL = os.getenv("LLM_MODEL")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL")
DATA_DIR = os.getenv("DATA_DIR")
SIMILARITY_TOP_K = int(os.getenv("SIMILARITY_TOP_K", 3))
QDRANT_URL = os.getenv("QDRANT_URL")
COLLECTION_NAME = os.getenv("SELFRAG_COLLECTION_NAME", "self_rag_docs")

mlflow.set_tracking_uri("http://127.0.0.1:5000")
mlflow.set_experiment("Excalibur Phase II -SelfRAG")

tester = ResponseRelevancyTester()

# Control Tokens:
_RETRIEVAL_TOKENS = ["[No Retrieval]", "[Retrieval]"]
_RELEVANCE_TOKENS = ["[Irrelevant]", "[Relevant]"]
_GROUND_TOKENS = ["[Supported]", "[Partially supported]", "[No support]", "[Fully supported]"]
_UTILITY_TOKENS = ["[Utility:1]", "[Utility:2]", "[Utility:3]", "[Utility:4]", "[Utility:5]"]

_CTRL_TOKENS = _RELEVANCE_TOKENS + _RETRIEVAL_TOKENS + _GROUND_TOKENS + _UTILITY_TOKENS

# Prompts:
RETRIEVAL_PROMPT = """You are an AI assistant specializing in U.S. federal civil litigation law.  
Decide if you must retrieve additional information from the legal knowledge base to answer the question precisely.

Example 1  
Question: What are the health benefits of regular exercise?  
Answer: [No Retrieval]

Example 2  
Question: Under Federal Rule of Civil Procedure 12(b)(6), what standard does the court apply to a motion to dismiss?  
Answer: [Retrieval]

Now decide:
Question: {query_str}
Answer with exactly one of these tokens and nothing else:
- [Retrieval]
- [No Retrieval]"""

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

GENERATION_WITHOUT_RETRIEVAL_PROMPT = """You are an AI assistant.Dont give Answer to question using your knowledge.
Question: {query_str}
"""

@dataclass
class SelfRAGSegment:
    """Represents a generated segment with control tokens."""
    text: str
    relevance_score: float
    support_score: float
    utility_score: float
    final_score: float
    passage_id: int

class QueryEngine(CustomQueryEngine):
    retriever: Any = Field(description="Document retriever")
    llm: Any = Field(description="Language model")

    def __init__(self, retriever, llm, **kwargs):
        super().__init__(retriever=retriever, llm=llm, **kwargs)
        self._current_query: str = ""

    def _llm_complete_with_tracking(self, prompt: str) -> str:
        response = self.llm.complete(prompt)
        text = str(response)
        return text

    def _determine_retrieval_need(self, query_str: str) -> bool:
        prompt = RETRIEVAL_PROMPT.format(query_str=query_str)
        resp = self._llm_complete_with_tracking(prompt)
        decision = "[Retrieval]" in resp
        logger.info(f"Retrieval decision: {decision}")
        return decision

    def _extract_relevance_score(self, text: str) -> float:
        return 1.0 if "[Relevant]" in text else 0.0

    def _extract_support_score(self, text: str) -> float:
        if "[Fully supported]" in text: return 1.0
        if "[Partially supported]" in text: return 0.5
        return 0.0

    def _extract_utility_score(self, text: str) -> float:
        for i in range(5, 0, -1):
            if f"[Utility:{i}]" in text:
                return (i - 1) / 4.0
        return 0.5

    def _calculate_final_score(self, rel: float, sup: float, uti: float) -> float:
        base = 0.5 * rel + 0.3 * sup + 0.2 * uti
        var = (random.random() - 0.5) * 0.1
        return max(0.0, min(1.0, base + var))

    def _clean_answer_text(self, text: str) -> str:
        """Enhanced cleaning that removes all control tokens and extra whitespace"""
        for tok in _CTRL_TOKENS:
            text = text.replace(tok, "")
        text = text.replace("</s>", "").replace("<|endoftext|>", "")
        text = text.replace("Answer:", "").replace("Response:", "")
        text = re.sub(r'\s+', ' ', text).strip()
        
        evaluation_patterns = [
            r'\[Relevant\]|\[Irrelevant\]',
            r'\[Fully supported\]|\[Partially supported\]|\[No support\]',
            r'\[Utility:[1-5]\]'
        ]
        for pattern in evaluation_patterns:
            text = re.sub(pattern, '', text)
        
        text = re.sub(r'\s+', ' ', text).strip()
        
        return text

    def _process_single_passage(self, passage_id: int, passage: str) -> SelfRAGSegment:
        """Runs the LLM evaluation+scoring on one passage."""
        logger.info(f"Processing passage {passage_id+1}")
        prompt = GENERATION_WITH_RETRIEVAL_PROMPT.format(
            context_str=passage, query_str=self._current_query
        )
        out = self._llm_complete_with_tracking(prompt)
        rel = self._extract_relevance_score(out)
        sup = self._extract_support_score(out)
        uti = self._extract_utility_score(out)
        final = self._calculate_final_score(rel, sup, uti)
        clean = self._clean_answer_text(out)
        
        logger.info(
            f"Passage {passage_id+1}: Rel={rel:.2f}, Sup={sup:.2f}, Uti={uti:.2f}, Final={final:.2f}"
        )
        
        return SelfRAGSegment(
            text=clean,
            relevance_score=rel,
            support_score=sup,
            utility_score=uti,
            final_score=final,
            passage_id=passage_id
        )

    def _generate_segments_with_retrieval(self, query_str: str, passages: List[str]) -> List[SelfRAGSegment]:
        """Evaluate all passages in parallel threads."""
        logger.info(f"Generating {len(passages)} segments in parallel")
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

        logger.info(f"Completed parallel generation: {len(segments)} segments")
        return segments

    def _generate_segment_without_retrieval(self, query_str: str) -> SelfRAGSegment:
        logger.info("Generating segment without retrieval")
        prompt = GENERATION_WITHOUT_RETRIEVAL_PROMPT.format(query_str=query_str)
        out = self._llm_complete_with_tracking(prompt)
        sup = self._extract_support_score(out)
        uti = self._extract_utility_score(out)
        final = 0.6 * sup + 0.4 * uti
        clean = self._clean_answer_text(out)
        return SelfRAGSegment(clean, 1.0, sup, uti, final, -1)

    def _critique_and_select_best_segment(self, segments: List[SelfRAGSegment]) -> SelfRAGSegment:
        if not segments:
            return None
        best = max(segments, key=lambda s: s.final_score)
        logger.info(f"Selected best segment with score: {best.final_score:.2f}")
        return best

    def custom_query(self, query_str: str) -> Response:
        logger.info(f"Processing query: {query_str}")

        with mlflow.start_run(run_name=f"SelfRAG_Query_{uuid.uuid4()}", nested=True):
            start_time = time.time()
            
            logger.info("Determining retrieval need")
            if not self._determine_retrieval_need(query_str):
                logger.info("No retrieval needed, generating direct answer")
                seg = self._generate_segment_without_retrieval(query_str)
                latency = time.time() - start_time
                
                mlflow.log_param("Model", LLM_MODEL)
                mlflow.log_param("Retrieval_Used", False)
                mlflow.log_metric("Self-RAG Latency", latency)
                
                return Response(response=seg.text, source_nodes=[])

            #Retrieve passages:
            logger.info("Retrieving passages")
            docs = self.retriever.retrieve(query_str)
            passages = [d.node.text for d in docs] if docs else []
            if not passages:
                logger.info("No passages found, generating direct answer")
                seg = self._generate_segment_without_retrieval(query_str)
                latency = time.time() - start_time
                
                mlflow.log_param("Model", LLM_MODEL)
                mlflow.log_param("Retrieval_Used", False)
                mlflow.log_param("Passages_Found", 0)
                mlflow.log_metric("Self-RAG Latency", latency)
                
                return Response(response=seg.text, source_nodes=[])

            logger.info(f"Retrieved {len(passages)} passages")

            logger.info("Scoring passages")
            segments = self._generate_segments_with_retrieval(query_str, passages)
            best = self._critique_and_select_best_segment(segments)
            
            if not best:
                logger.info("No good segments found, generating direct answer")
                best = self._generate_segment_without_retrieval(query_str)

            source_nodes = []
            if best.passage_id >= 0:
                source_nodes = [
                    NodeWithScore(
                        node=TextNode(text=passages[best.passage_id], id_=str(best.passage_id)),
                        score=best.relevance_score,
                    )
                ]

            latency = time.time() - start_time
            
            mlflow.log_param("Model", LLM_MODEL)
            mlflow.log_param("SimilarityTopK", SIMILARITY_TOP_K)
            mlflow.log_param("Retrieval_Used", True)
            mlflow.log_param("Passages_Found", len(passages))
            mlflow.log_param("Segments_Generated", len(segments))
            mlflow.log_metric("Self-RAG Latency", latency)
            mlflow.log_metric("Best_Segment_Score", best.final_score)
            mlflow.log_metric("Relevance_Score", best.relevance_score)
            mlflow.log_metric("Support_Score", best.support_score)
            mlflow.log_metric("Utility_Score", best.utility_score)
            
            return Response(response=best.text, source_nodes=source_nodes)

def load_documents():
    logger.info(f"Loading documents from {DATA_DIR}")
    reader = SimpleDirectoryReader(DATA_DIR, recursive=True)
    raw_documents = reader.load_data()
    splitter = TokenTextSplitter(chunk_size=512, chunk_overlap=50)
    pipeline = IngestionPipeline(transformations=[splitter])
    documents = pipeline.run(documents=raw_documents)

    for doc in documents:
        if hasattr(doc, 'metadata'):
            cleaned = {}
            if 'page_label' in doc.metadata:
                cleaned['page'] = doc.metadata['page_label']
            doc.metadata = cleaned

    logger.info(f"Loaded {len(documents)} documents successfully")
    return documents

def setup_qdrant():
    logger.info("Setting up Cloud Qdrant vector store")
    client = QdrantClient(
        url=os.getenv("QDRANT_URL"),
        api_key=os.getenv("QDRANT_API_KEY"),
        prefer_grpc=False
    )
    collection_name = COLLECTION_NAME
    try:
        client.delete_collection(collection_name=collection_name)
        logger.info(f"Deleted existing collection: {collection_name}")
    except:
        pass
    vector_store = QdrantVectorStore(
        client=client,
        collection_name=collection_name,
        batch_size=150,
    )
    logger.info(f"Cloud Qdrant setup complete with collection: {collection_name}")
    return vector_store

def setup_llm_and_embeddings():
    Settings.llm = OpenAI(model=LLM_MODEL, api_key=OPENAI_API_KEY)
    Settings.embed_model = OpenAIEmbedding(model=EMBEDDING_MODEL, api_key=OPENAI_API_KEY,batch_size=150)
    logger.info("LLM and embeddings setup complete")
    return Settings.llm

def build_index(documents, vector_store):
    logger.info("Building vector index")
    storage_context = StorageContext.from_defaults(vector_store=vector_store)
    index = VectorStoreIndex.from_documents(documents, storage_context=storage_context, embed_batch_size=150)
    logger.info("Vector index built successfully")
    return index

def create_self_rag_query_engine(index, llm):
    """Self-RAG query engine."""
    
    logger.info("Creating Self-RAG query engine")
    retriever = index.as_retriever(similarity_top_k=SIMILARITY_TOP_K)
    query_engine = QueryEngine(retriever, llm)
    logger.info("Self-RAG query engine created successfully")
    return query_engine

def process_query(query_engine, question):
    logger.info(f"Processing query: {question}")

    with mlflow.start_run(run_name=f"SelfRAG_Run_{uuid.uuid4()}", nested=False):
        mlflow.set_tag("rag_type", "self-rag")
        parent_start = time.time()

        with mlflow.start_run(run_name=f"Layer2_SelfRAG_{uuid.uuid4()}", nested=True):
            start_time = time.time()
            response = query_engine.query(question)
            latency = time.time() - start_time

            mlflow.log_param("Model", LLM_MODEL)
            mlflow.log_param("SimilarityTopK", SIMILARITY_TOP_K)
            mlflow.log_metric("Layer 2 - Self-RAG Latency", latency)

        response_text = str(response)

        tester.RunEvaluation(question, response_text)

        total_latency = time.time() - parent_start
        mlflow.log_metric("Total Self-RAG Latency", total_latency)

        return response_text
# Self-RAG :
@st.cache_resource
def initialize_self_rag_system():
    try:
        documents = load_documents()
        vector_store = setup_qdrant()
        llm = setup_llm_and_embeddings()
        index = build_index(documents, vector_store)
        query_engine = create_self_rag_query_engine(index, llm)
        logger.info("Data Ingested, system initialized successfully")
        return query_engine
    except Exception as e:
        logger.exception("Error initializing Self-RAG system")
        st.error(f"Error initializing system: {e}")
        return None

def main():
    st.title("Self_RAG")    
    query_engine = initialize_self_rag_system()
    if query_engine:
        question = st.text_input("Enter Your Question:", placeholder="question here")
        
        if st.button("Get Answer"):
            if question.strip():
                with st.spinner("thinking..."):
                    answer = process_query(query_engine, question)

                st.write("### Answer:")
                st.write(answer)
            else:
                st.warning("Enter the question")
    else:
        st.error("Check your configuration.")

if __name__ == "__main__":
    main()