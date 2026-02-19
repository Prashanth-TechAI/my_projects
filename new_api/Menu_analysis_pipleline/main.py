from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import os
import uuid
import logging
import asyncio
from typing import Dict, Any, List
import boto3
from botocore.exceptions import ClientError
import tempfile
from services.LayoutOCR import MenuExtractor
from services.DishExtractor import parse_menu_slim
from services.IntelligenceSystem import enrich_menu_with_llm
from models_menu.model import MenuAnalysisResponse, FileUploadValidation
from dotenv import load_dotenv
from services.Oil_Inference import process_menu_for_oil_analysis
# from approaches.NerFuzz import process_menu_with_oil_analysis
from models_menu.model import MenuAnalysisResponse, FileUploadValidation

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Menu Analysis System API")

S3_BUCKET = os.getenv("S3_BUCKET")
S3_PREFIX = (os.getenv("S3_PREFIX", "")).strip("/")
_s3 = boto3.client("s3")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

extractor = MenuExtractor()

@app.on_event("startup")
async def startup_event():
    logger.info("Starting Menu Analysis System - Initializing models...")
    
    initialization_results = {
        "yolo_model": False,
        "textract": False,
        "doctr": False,
        "zero_shot_models": False,
        "groq_connection": False
    }
    
    try:
        # Initialize core OCR models
        logger.info("Loading YOLO section detection model...")
        yolo_result = await asyncio.get_event_loop().run_in_executor(None, extractor._initialize_model)
        initialization_results["yolo_model"] = yolo_result
        
        logger.info("Initializing Textract client...")
        textract_result = await asyncio.get_event_loop().run_in_executor(None, extractor._initialize_textract)
        initialization_results["textract"] = textract_result
        
        if hasattr(extractor, '_initialize_doctr'):
            logger.info("Loading DocTR OCR model...")
            doctr_result = await asyncio.get_event_loop().run_in_executor(None, extractor._initialize_doctr)
            initialization_results["doctr"] = doctr_result
        
        # Pre-load zero-shot models
        logger.info("Loading zero-shot classification models...")
        zero_shot_result = await asyncio.get_event_loop().run_in_executor(None, _initialize_zero_shot_models)
        initialization_results["zero_shot_models"] = zero_shot_result
        
        # Test Groq API connection
        logger.info("Testing Groq API connection...")
        groq_result = await asyncio.get_event_loop().run_in_executor(None, _test_groq_connection)
        initialization_results["groq_connection"] = groq_result
        
        successful = sum(1 for result in initialization_results.values() if result)
        total = len(initialization_results)
        
        if successful >= 3:
            logger.info("System ready for requests!")
        else:
            logger.warning("Limited functionality - some models failed to load")
        
    except Exception as e:
        logger.error(f"Startup failed: {e}")

def _initialize_zero_shot_models() -> bool:
    """Pre-load zero-shot models to avoid cold starts"""
    try:
        # Load enrichment model
        from fallbacks.Fallback_Zint import BatchedZeroShotTransformer
        global _enricher_model
        _enricher_model = BatchedZeroShotTransformer(batch_size=16)
        
        # Load oil analysis model  
        from fallbacks.Zeroshort import IntelligentZeroShotOilPredictor
        global _oil_model
        _oil_model = IntelligentZeroShotOilPredictor()
        
        return (_enricher_model.zero_shot_pipeline is not None and 
                _oil_model.classifier is not None)
        
    except Exception as e:
        logger.error(f"Zero-shot models failed: {e}")
        return False

def _test_groq_connection() -> bool:
    """Quick test of Groq API"""
    try:
        from groq import Groq
        import os
        
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            return False
        
        client = Groq(api_key=api_key)
        response = client.chat.completions.create(
            messages=[{"role": "user", "content": "test"}],
            model="llama-3.3-70b-versatile",
            max_tokens=1,
            timeout=5
        )
        
        return bool(response and response.choices)
        
    except Exception as e:
        logger.error(f"Groq test failed: {e}")
        return False

# Global model instances
_enricher_model = None
_oil_model = None

def _test_services():
    results = {
        "yolo_model": False,
        "textract": False, 
        "doctr": False,
        "llm": False
    }
    
    try:
        results["yolo_model"] = extractor.model is not None
    except:
        pass
    
    try:
        results["textract"] = extractor.textract_client is not None
    except:
        pass
    
    try:
        if hasattr(extractor, 'doctr_predictor'):
            results["doctr"] = extractor.doctr_predictor is not None
    except:
        pass
    
    try:
        test_blocks = [{"title": "Test", "text": "Test item"}]
        parse_menu_slim(test_blocks)
        results["llm"] = True
    except:
        pass
    
    return results

def _make_s3_key(filename: str) -> str:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "jpg"
    base = f"{S3_PREFIX}/menu-analysis-uploads" if S3_PREFIX else "MAS-uploads"
    return f"{base}/{uuid.uuid4()}.{ext}"

async def _upload_to_s3_async(file_content: bytes, filename: str, content_type: str) -> str:
    if not S3_BUCKET:
        return None
    
    try:
        s3_key = _make_s3_key(filename)
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None,
            lambda: _s3.put_object(
                Bucket=S3_BUCKET,
                Key=s3_key,
                Body=file_content,
                ContentType=content_type or "application/octet-stream"
            )
        )
        logger.info(f"S3 upload successful: {s3_key}")
        return s3_key
    except Exception as e:
        logger.error(f"S3 upload failed: {e}")
        return None

def _ocr_sections_to_blocks(ocr_result: Dict[str, Any]) -> List[Dict[str, str]]:
    blocks: List[Dict[str, str]] = []
    for sec in ocr_result.get("sections", []):
        title = (sec.get("title") or "").strip()
        lines = [title] if title else []
        lines.extend(sec.get("content", []) or [])
        text = "\n".join(ln for ln in lines if ln and ln.strip())
        if text:
            blocks.append({"title": title or "Menu Items", "text": text})
    return blocks

async def _process_menu_extraction(file_content: bytes, filename: str) -> Dict[str, Any]:
    with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(filename)[1] or ".png") as tmp:
        tmp.write(file_content)
        tmp_path = tmp.name
    
    try:
        loop = asyncio.get_event_loop()
        ocr_result = await loop.run_in_executor(None, extractor.extract_menu, tmp_path)
        
        if not ocr_result.get("success"):
            raise HTTPException(status_code=422, detail=f"OCR failed: {ocr_result.get('error', 'Unknown error')}")
        
        blocks = _ocr_sections_to_blocks(ocr_result)
        if not blocks:
            raise HTTPException(status_code=422, detail="No OCR text blocks to parse")
        
        parsed_menu_data = await loop.run_in_executor(None, parse_menu_slim, blocks)
        enriched_menu_data = await loop.run_in_executor(None, enrich_menu_with_llm, parsed_menu_data)
        # nerfinal = await loop.run_in_executor(None, process_menu_with_oil_analysis, slim)
        # return nerfinal
        llm_oil_analysis = await loop.run_in_executor(None, process_menu_for_oil_analysis, enriched_menu_data)
        return llm_oil_analysis
        
    finally:
        try:
            os.remove(tmp_path)
        except:
            pass

@app.post("/menu-analysis-api", response_model=MenuAnalysisResponse)
async def parse_menu_llm_enriched_api(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(..., description="Menu image file")
):
    try:
        # Validate uploaded file only
        content = await file.read()
        file_validation = FileUploadValidation(
            filename=file.filename or "unknown.png",
            content_type=file.content_type,
            size_bytes=len(content)
        )
        
        logger.info(f"Processing menu: {file_validation.filename}")
        
        result = await _process_menu_extraction(content, file_validation.filename)
        
        response = MenuAnalysisResponse(
            restaurant_type=result.get("restaurant_type", "unknown"),
            sections=result.get("sections", [])
        )
        
        return response
        
    except ValueError as e:
        # File validation errors
        raise HTTPException(status_code=400, detail=str(e))
        
    except Exception as e:
        logger.exception("Menu analysis failed")
        raise HTTPException(status_code=500, detail="Internal server error")
    
@app.get("/healthz")
async def health_check():
    return {"status": "ok"}

@app.get("/status")
async def service_status():
    try:
        loop = asyncio.get_event_loop()
        test_results = await loop.run_in_executor(None, _test_services)
        return {
            "status": "ok",
            "services": test_results,
            "s3_configured": S3_BUCKET is not None
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

