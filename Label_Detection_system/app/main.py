import os
import cv2
import time
import uuid
import boto3
import numpy as np
import uvicorn
import logging
import asyncio
from fastapi import FastAPI, UploadFile, File, HTTPException, Request, BackgroundTasks
from fastapi.responses import JSONResponse
from secret_manager import AwsSecretManager
from TextPreprocess import SmartTextEnhancer
from AWS_Textract import extract_product_label_text, format_product_label_output, get_ocr_status
from LabelParser import run_llm_parse
from AliasBuster import detect_seed_oils

logging.basicConfig(level=logging.INFO, format="ts=%(asctime)s level=%(levelname)s msg=%(message)s")
log = logging.getLogger("label-detection")

secret_key_obj = AwsSecretManager()
is_secret = secret_key_obj.get_secrets()
log.info(f"is_secret={is_secret}")

app = FastAPI(title="Label Detection API")

S3_BUCKET = os.getenv("S3_BUCKET")
S3_PREFIX = (os.getenv("S3_PREFIX") or "").strip("/")
_s3 = boto3.client("s3")

ALLOWED_CT = {"image/jpeg", "image/png", "image/tiff", "image/bmp"}
MAX_BYTES = 12 * 1024 * 1024
MAX_SIDE = 2500

def _get_ingredients_list(parsed_obj):
    if not isinstance(parsed_obj, dict):
        return None
    for k in ("INGREDIENTS", "ingredients", "ingredients_section"):
        v = parsed_obj.get(k)
        if isinstance(v, list):
            return [str(x).strip() for x in v if str(x).strip()]
        if isinstance(v, str) and v.strip():
            parts = [p.strip() for p in v.split(",") if p.strip()]
            return parts or None
    return None

def _make_s3_key(filename: str) -> str:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "jpg"
    base = f"{S3_PREFIX}/Label-Analysis-uploads" if S3_PREFIX else "LDS-uploads"
    return f"{base}/{uuid.uuid4()}.{ext}"

async def upload_to_s3_background(data: bytes, content_type: str, filename: str):
    if not S3_BUCKET:
        return
    
    try:
        s3_key = _make_s3_key(filename)
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None, 
            lambda: _s3.put_object(
                Bucket=S3_BUCKET, 
                Key=s3_key, 
                Body=data, 
                ContentType=content_type or "application/octet-stream"
            )
        )
        log.info(f"s3_put_ok=1 key={s3_key} bytes={len(data)} ct={content_type}")
    except Exception as e:
        log.exception(f"s3_put_ok=0 err={type(e).__name__}")

@app.middleware("http")
async def request_logger(request: Request, call_next):
    req_id = f"ld-{uuid.uuid4().hex[:12]}"
    start = time.time()
    try:
        response = await call_next(request)
        dur_ms = int((time.time() - start) * 1000)
        log.info(f"req_id={req_id} method={request.method} path={request.url.path} status={response.status_code} dur_ms={dur_ms}")
        response.headers["X-Request-ID"] = req_id
        return response
    except Exception as e:
        dur_ms = int((time.time() - start) * 1000)
        log.exception(f"req_id={req_id} method={request.method} path={request.url.path} unhandled_exc={type(e).__name__} dur_ms={dur_ms}")
        raise

@app.post("/label-detection")
async def ocr(background_tasks: BackgroundTasks, file: UploadFile = File(...)):

    if file.content_type not in ALLOWED_CT:
        raise HTTPException(status_code=415, detail="Upload PNG/JPEG/TIFF/BMP")
    
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty file")
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File too large")
    
    log.info("OCR processing started with primary AWS Textract, fallback DocTR")

    background_tasks.add_task(
        upload_to_s3_background, 
        data, 
        file.content_type, 
        file.filename or "upload.jpg"
    )

    try:
        nparr = np.frombuffer(data, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_UNCHANGED)
        if img is None:
            raise HTTPException(status_code=400, detail="Invalid image file")
        
        if len(img.shape) == 3 and img.shape[2] == 4:
            img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        elif len(img.shape) == 2:
            img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
        
        h, w = img.shape[:2]
        if max(h, w) > MAX_SIDE:
            scale = MAX_SIDE / float(max(h, w))
            img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
        # cv2.imwrite("last_upload.jpg", img)
        enhancer = SmartTextEnhancer()
        t0 = time.time()
        processed_img = enhancer.enhance_text(img)
        t1 = time.time()
        # cv2.imwrite("last_processed.jpg", processed_img)
        
        try:
            extracted_text = extract_product_label_text(processed_img)
            ocr_error = None
        except Exception as e:
            log.error(f"OCR processing failed: {e}")
            ocr_error = str(e)
            raise HTTPException(status_code=500, detail=f"OCR processing failed: {ocr_error}")
        
        t2 = time.time()
        formatted_text = format_product_label_output(extracted_text)
        t3 = time.time()
        
        sections_found = []
        if formatted_text and "No text detected" not in formatted_text:
            up = formatted_text.upper()
            if "INGREDIENT" in up:
                sections_found.append("Ingredients List")
            if any(t in up for t in ["NUTRITION", "PROTEIN", "VITAMIN", "CALCIUM"]):
                sections_found.append("Nutritional Information")
            if "CONTAIN" in up:
                sections_found.append("Allergen Information")
            if any(t in up for t in ["SERVING", "PORTION"]):
                sections_found.append("Serving Information")
        
        try:
            parsed = run_llm_parse(formatted_text or "")
            # print(parsed)
        except Exception as e:
            log.warning(f"llm_parse_failed={type(e).__name__}: {e}")
            parsed = {"INGREDIENTS": [], "NUTRITION_FACTS": [], "SERVING_SIZE": []}
        t4 = time.time()
        
        ing_list = _get_ingredients_list(parsed)
        hits = detect_seed_oils(formatted_text or "", ing_list)
        seed_oil_names = sorted({h.get("canonical") for h in hits if h.get("canonical")})
        if not seed_oil_names:
            seed_oil_names = ["No seed oils present in this product label."]
        
        t5 = time.time()
        ocr_status = get_ocr_status()
        ocr_method_used = "AWS Textract (primary)" if ocr_status.get("textract_available") else "DocTR (fallback)"
        
        log.info(
            f"pipeline_ok=1 ocr_method={ocr_method_used} enh_ms={int((t1-t0)*1000)} "
            f"ocr_ms={int((t2-t1)*1000)} fmt_ms={int((t3-t2)*1000)} "
            f"llm_ms={int((t4-t3)*1000)} rules_ms={int((t5-t4)*1000)} "
            f"sections={len(sections_found)} oils={len(seed_oil_names)}"
        )
        
        response_data = {
            # "extracted_text": formatted_text,
            # "parsed": parsed,
            "seed_oils": seed_oil_names,
        }
        
        return JSONResponse(content=response_data)
        
    except HTTPException:
        raise
    except Exception as e:
        log.exception(f"pipeline_ok=0 err={type(e).__name__}")
        raise HTTPException(status_code=500, detail="OCR processing failed")

@app.on_event("startup")
def warmup():
    try:
        from AWS_Textract import get_ocr_status, extract_product_label_text
        import numpy as np
        
        dummy = np.ones((2,2,3), dtype=np.uint8) * 255
        
        try:
            extract_product_label_text(dummy)
            log.info("warmup_ocr=ok")
        except Exception as e:
            log.warning(f"warmup_ocr=partial reason={type(e).__name__} msg={e}")
        
        status = get_ocr_status()
        log.info(f"warmup_status={status}")
        
    except Exception as e:
        log.warning(f"warmup_failed reason={type(e).__name__} msg={e}")

@app.get("/health")
def health():
    try:
        ocr_status = get_ocr_status()
        return {"ok": True, "ocr_status": ocr_status,
                "primary_ocr": "AWS Textract", "fallback_ocr": "DocTR"}
    except Exception as e:
        return {"ok": False, "ocr_status": {"error": "unavailable", "details": str(e)},
                "primary_ocr": "AWS Textract", "fallback_ocr": "DocTR"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)