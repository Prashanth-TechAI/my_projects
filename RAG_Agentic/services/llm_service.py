import logging
from functools import lru_cache
from utils.llm_utils import suggest_followup_questions
from services.qdrant_service import QdrantService
from utils.embeddings import embedding_model
from utils.llm_utils import RAG_PROMPT
from utils.groq_llm import GroqLLM
from utils.config import settings

_SELECTED_COMPANY_COLLECTION = None

def set_selected_company_collection(collection_name: str):
    global _SELECTED_COMPANY_COLLECTION
    _SELECTED_COMPANY_COLLECTION = collection_name

class LLMService:
    def __init__(self):
        if not _SELECTED_COMPANY_COLLECTION:
            raise ValueError("No company selected. Please call /company/select first.")
        self.collection_name = _SELECTED_COMPANY_COLLECTION
        self.qdrant = QdrantService()
        self.qdrant.create_collection(self.collection_name)

    @lru_cache(maxsize=256)
    def _get_cached_response(self, query: str, conversation_history: str):
        query_vector = embedding_model.embed_query(query)
        results = self.qdrant.search(self.collection_name, query_vector, limit=5)
        retrieved_context = "\n".join(r.payload.get("text", "") for r in results)
        prompt = RAG_PROMPT.format(
            question=query,
            context=retrieved_context,
            chat_history=conversation_history or ""
        )
        logging.debug(f"[LLMService] Constructed prompt: {prompt[:300]}...")

        llm = GroqLLM(
            model="llama-3.3-70b-versatile",
            api_key=settings.GROQ_API_KEY
        )
        answer = llm.predict(prompt).strip()
        return answer, []

    def get_response(self, query: str, conversation_history: str):
        answer, _ = self._get_cached_response(query, conversation_history)
        followups = self.suggest_next_questions(query, answer)
        return answer, followups

    def suggest_next_questions(self, query: str, answer: str):
        return suggest_followup_questions(query, answer)
