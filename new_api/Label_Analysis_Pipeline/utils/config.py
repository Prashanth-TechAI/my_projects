SECRET_NAME=""
AWS_REGION_NAME="us-east-2"

import os
from dotenv import load_dotenv
import torch

load_dotenv()

class Settings:
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "compound-beta-mini")
    AWS_ACCESS_KEY_ID: str = os.getenv("AWS_ACCESS_KEY_ID", "")
    AWS_SECRET_ACCESS_KEY: str = os.getenv("AWS_SECRET_ACCESS_KEY", "")
    AWS_REGION: str = os.getenv("AWS_REGION", "us-east-2")
    S3_BUCKET: str = os.getenv("S3_BUCKET", "")
    S3_PREFIX: str = os.getenv("S3_PREFIX", "")
    
    DET_ARCH = "db_resnet50"
    RECO_ARCH = "parseq"
    DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    TEXTRACT_TIMEOUT = 30
    DOCTR_TIMEOUT = 60
    MIN_CONFIDENCE_THRESHOLD = 50.0
    TEXTRACT_SYNC_MAX_BYTES = 5 * 1024 * 1024

    TEXTRACT_FAILURE_THRESHOLD = 3
    TEXTRACT_RESET_TIMEOUT = 300

    
settings = Settings()

def sanitize_company_name(name: str) -> str:
    return name.strip().lower().replace(" ", "_").replace("/", "_").replace("\\", "_")