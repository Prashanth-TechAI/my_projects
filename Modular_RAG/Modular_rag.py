import os
import logging
import streamlit as st
import time
import tiktoken
import numpy as np
from dotenv import load_dotenv
from llama_index.core import SimpleDirectoryReader, VectorStoreIndex, Settings, StorageContext
from llama_index.llms.openai import OpenAI
from llama_index.embeddings.openai import OpenAIEmbedding
from llama_index.vector_stores.qdrant import QdrantVectorStore
from llama_index.core.prompts import PromptTemplate
from llama_index.core.ingestion import IngestionPipeline
from llama_index.core.node_parser import TokenTextSplitter
from qdrant_client import QdrantClient
import mlflow
import uuid
from ResponseRelevency import ResponseRelevancyTester

load_dotenv()

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=logging.INFO
)
logging.getLogger("llama_index").setLevel(logging.INFO)
logging.getLogger("qdrant_client").setLevel(logging.INFO)
logging.getLogger("httpx").setLevel(logging.INFO)
logger = logging.getLogger(__name__)

OPENAI_API_KEY    = os.getenv("OPENAI_API_KEY")
LLM_MODEL         = os.getenv("LLM_MODEL", "gpt-4o-mini")
EMBEDDING_MODEL   = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
DATA_DIR          = os.getenv("DATA_DIR", "data")
SIMILARITY_TOP_K  = int(os.getenv("SIMILARITY_TOP_K", "3"))
QDRANT_URL        = os.getenv("QDRANT_URL")
COLLECTION_NAME   = os.getenv("RAG_COLLECTION_NAME", "rag_docs")
QDRANT_API_KEY    = os.getenv("QDRANT_API_KEY")

mlflow.set_tracking_uri("http://127.0.0.1:5000")
mlflow.set_experiment("Excalibur Phase II - RAG")

tester = ResponseRelevancyTester()

SYSTEM_PROMPT = """You are a legal AI assistant specializing in U.S. court documents.
Context :{context_str}
Question:{query_str}
Answer accurately with clarity. Remove these control tokens from your response: [Irrelevant] [No support] [Utility:1-5]
""".strip()

def load_documents():
    logger.info(f"Loading documents from {DATA_DIR}")
    reader    = SimpleDirectoryReader(DATA_DIR, recursive=True)
    raw_docs  = reader.load_data()
    splitter  = TokenTextSplitter(chunk_size=512, chunk_overlap=50)
    pipeline  = IngestionPipeline(transformations=[splitter])
    documents = pipeline.run(documents=raw_docs)

    for doc in documents:
        if hasattr(doc, "metadata"):
            cleaned = {}
            if "page_label" in doc.metadata:
                cleaned["page"] = doc.metadata["page_label"]
            doc.metadata = cleaned

    logger.info(f"Loaded {len(documents)} documents successfully")
    return documents

def setup_qdrant():
    logger.info("Setting up Cloud Qdrant vector store")
    client = QdrantClient(
        url=os.getenv("QDRANT_URL"),
        api_key=os.getenv("QDRANT_API_KEY"),
        prefer_grpc=True
    )
    try:
        client.delete_collection(collection_name=COLLECTION_NAME)
        logger.info(f"Deleted existing collection: {COLLECTION_NAME}")
    except:
        pass

    vector_store = QdrantVectorStore(
        client=client,
        collection_name=COLLECTION_NAME,
        batch_size=150,
    )
    logger.info(f"Qdrant setup complete (batch_size=150) for collection: {COLLECTION_NAME}")
    return vector_store

def setup_llm_and_embeddings():
    Settings.llm = OpenAI(
        model=LLM_MODEL,
        api_key=OPENAI_API_KEY
    )
    Settings.embed_model = OpenAIEmbedding(
        model=EMBEDDING_MODEL,
        api_key=OPENAI_API_KEY,
        batch_size=150
    )
    logger.info("LLM and Embedding model setup complete (batch_size=150)")

def build_index(documents, vector_store):
    logger.info("Building vector index")
    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    index = VectorStoreIndex.from_documents(
        documents,
        storage_context=storage_context,
        embed_batch_size=150
    )
    logger.info("Vector index built successfully (embed_batch_size=150)")
    return index

def create_query_engine(index):
    logger.info("Creating RAG query engine")
    prompt_template = PromptTemplate(SYSTEM_PROMPT)
    query_engine    = index.as_query_engine(
        similarity_top_k=SIMILARITY_TOP_K,
        text_qa_template=prompt_template,
        node_postprocessors=[],
        response_mode="compact"
    )
    logger.info("RAG query engine created successfully")
    return query_engine

@st.cache_resource
def initialize_rag_system():
    try:
        docs         = load_documents()
        vector_store = setup_qdrant()
        setup_llm_and_embeddings()
        index        = build_index(docs, vector_store)
        qe           = create_query_engine(index)
        logger.info("Data ingested, system initialized successfully")
        return qe
    except Exception as e:
        st.error(f"Error initializing system: {e}")
        return None

def process_query(query_engine, question):
    logger.info(f"Processing query: {question}")

    with mlflow.start_run(run_name=f"ModularRAG_Run_{uuid.uuid4()}", nested=False):
        mlflow.set_tag("rag_type", "modular-rag")
        parent_start = time.time()

        with mlflow.start_run(run_name=f"Layer2_Retrieval_{uuid.uuid4()}", nested=True):
            start_time = time.time()
            response = query_engine.query(question)
            latency = time.time() - start_time

            mlflow.log_param("Model", LLM_MODEL)
            mlflow.log_param("SimilarityTopK", SIMILARITY_TOP_K)
            mlflow.log_metric("Layer 2 - Retrieval Latency", latency)

        response_text = str(response)

        tester.RunEvaluation(question, response_text)

        total_latency = time.time() - parent_start
        mlflow.log_metric("Total Modular-RAG Latency", total_latency)

        return response_text


def main():
    st.title("RAG System")
    qe = initialize_rag_system()
    if not qe:
        st.error("Failed to initialize system")
        return

    question = st.text_input("Enter your question:")
    if st.button("Get Answer"):
        if question.strip():
            with st.spinner("Retrieving answer..."):
                answer = process_query(qe, question)
                st.write(answer)
        else:
            st.warning("Please enter a question")

if __name__ == "__main__":
    main()
