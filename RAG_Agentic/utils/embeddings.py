import logging
import numpy as np
from sentence_transformers import SentenceTransformer

class SentenceTransformerEmbeddingWrapper:
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        try:
            self.model = SentenceTransformer(model_name)
            logging.info(f"[Embeddings] Loaded model: {model_name}")
        except Exception as e:
            logging.exception("[Embeddings] Error loading model")
            raise e

    def embed_documents(self, texts):
        embeddings = self.model.encode(texts, convert_to_numpy=True)
        return embeddings.tolist() if isinstance(embeddings, np.ndarray) else embeddings

    def embed_query(self, text: str):
        embedding = self.model.encode(text, convert_to_numpy=True)
        return embedding.tolist() if isinstance(embedding, np.ndarray) else embedding

embedding_model = SentenceTransformerEmbeddingWrapper()
