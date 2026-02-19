import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    MONGO_URI = os.getenv("MONGO_URI")
    GROQ_API_KEY = os.getenv("GROQ_API_KEY")
    MONGO_DB_NAME: str = os.getenv("MONGO_DB_NAME")
    
    # Updated Qdrant configuration
    QDRANT_HOST = os.getenv("QDRANT_HOST")
    QDRANT_PORT = int(os.getenv("QDRANT_PORT"))
    QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")  # Add this line
    QDRANT_URL = os.getenv("QDRANT_URL")   
    
    PORT = int(os.getenv("PORT", "8000"))
    ALLOWED_COLLECTIONS = [c.strip() for c in os.getenv("ALLOWED_COLLECTIONS", "").split(",")]
    VECTOR_DIMENSION = int(os.getenv("VECTOR_DIMENSION", "384"))
    PG_DBNAME = os.getenv("PG_DBNAME")
    PG_USER = os.getenv("PG_USER")
    PG_PASSWORD = os.getenv("PG_PASSWORD")
    PG_HOST = os.getenv("PG_HOST")
    PG_PORT = os.getenv("PG_PORT")
    INTENT_MODEL_PATH = os.getenv("INTENT_MODEL_PATH")
    LABEL_ENCODER_PATH = os.getenv("LABEL_ENCODER_PATH")
    VOCAB_PATH = os.getenv("VOCAB_PATH")
    COMPANY_SCHEMA = os.getenv("COMPANY_SCHEMA", "default_schema")

settings = Settings()

def sanitize_company_name(name: str) -> str:
    return name.strip().lower().replace(" ", "_").replace("/", "_").replace("\\", "_")
