import os
from dotenv import load_dotenv
import torch

load_dotenv()

class Settings:
    #groq settings:
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    #aws settings:
    AWS_ACCESS_KEY_ID: str = os.getenv("AWS_ACCESS_KEY_ID", "")
    AWS_SECRET_ACCESS_KEY: str = os.getenv("AWS_SECRET_ACCESS_KEY", "")
    AWS_REGION: str = os.getenv("AWS_REGION", "us-east-2")
    S3_BUCKET: str = os.getenv("S3_BUCKET", "")
    S3_PREFIX: str = os.getenv("S3_PREFIX", "")
    
    SECRET_NAME=""
    AWS_REGION_NAME="us-east-2"
    
    #ocr models settings:
    MODEL_REPO = "juliozhao/DocLayout-YOLO-DocStructBench"
    MODEL_FILE = "doclayout_yolo_docstructbench_imgsz1024.pt"
    YOLO_IMGSZ = 1024
    YOLO_CONF = 0.20
    CONFIDENCE_MIN = 50.0
    COLUMN_GAP_THRESHOLD = 0.05
    SECTION_GAP_THRESHOLD = 0.03
    AWS_REGION = "ap-south-1"
    USE_DOCTR_FALLBACK = "true"
    TEXTRACT_TIMEOUT = 30
    DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    CLASS_MAP = {0: "title", 1: "plain_text", 2: "table", 3: "figure"}
    TEXTRACT_SYNC_MAX_BYTES = 5 * 1024 * 1024
    TEXTRACT_FAILURE_THRESHOLD = 3
    TEXTRACT_RESET_TIMEOUT = 300
    DOCTR_TIMEOUT = 60
    MIN_CONFIDENCE_THRESHOLD = 50.0
    

    
    #llm parser:
    LLM_PARSER_MODEL = "llama-3.1-8b-instant"
    LLM_PARSER_REQ_TIMEOUT_S = int(os.getenv("GROQ_TIMEOUT_S", "60"))
    LLM_PARSER_MAX_RETRIES = int(os.getenv("GROQ_MAX_RETRIES", "3"))
    LLM_PARSER_RETRY_BACKOFF = float(os.getenv("GROQ_RETRY_BACKOFF", "2.0"))

    #intelligence system:
    INTELLIGENCE_SYSTEM_MODEL = "llama-3.3-70b-versatile"
    INTELLIGENCE_SYSTEM_REQ_TIMEOUT_S = int(os.getenv("GROQ_TIMEOUT_S", "60"))
    INTELLIGENCE_SYSTEM_MAX_RETRIES = int(os.getenv("GROQ_MAX_RETRIES", "3"))
    INTELLIGENCE_SYSTEM_RETRY_BACKOFF = float(os.getenv("GROQ_RETRY_BACKOFF", "2.0"))
    INTELLIGENCE_SYSTEM_ZEROSHORT_MODEL = "facebook/bart-large-mnli"
    
    #oil inference:
    OIL_INFERENCE_MODEL = "llama-3.3-70b-versatile"
    OIL_INFERENCE_REQ_TIMEOUT_S = int(os.getenv("GROQ_TIMEOUT_S", "60"))
    OIL_INFERENCE_MAX_RETRIES = int(os.getenv("GROQ_MAX_RETRIES", "3"))
    OIL_INFERENCE_ZEROSHORT_MODEL = "facebook/bart-large-mnli"
    
settings = Settings()

def sanitize_company_name(name: str) -> str:
    return name.strip().lower().replace(" ", "_").replace("/", "_").replace("\\", "_")