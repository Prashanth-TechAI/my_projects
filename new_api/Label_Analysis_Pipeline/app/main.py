import os
import cv2
import uuid
import numpy as np
import uvicorn
import logging
from fastapi import FastAPI, UploadFile, File, HTTPException, Request
from utils.secret_key import AwsSecretManager
from services.TextPreprocess import SmartTextEnhancer
from services.AWS_Textract import extract_product_label_text, format_product_label_output, get_ocr_status
from services.LableParse import parseFoodLabel
from NER.AliasBuster import detectSeedOilsHybrid
from models_labels.model import APIResponse

logging.basicConfig(level=logging.INFO, format="ts=%(asctime)s level=%(levelname)s msg=%(message)s")
log = logging.getLogger("label-detection")

secret_key_obj = AwsSecretManager()
is_secret = secret_key_obj.get_secrets()
log.info(f"is_secret={is_secret}")

app = FastAPI(title="Label Detection API")

ALLOWED_CT = {"image/jpeg", "image/png", "image/tiff", "image/bmp"}
MAX_BYTES = 12 * 1024 * 1024
MAX_SIDE = 2500

@app.middleware("http")
async def request_logger(request: Request, call_next):
    req_id = f"ld-{uuid.uuid4().hex[:12]}"
    try:
        response = await call_next(request)
        log.info(f"request={req_id} {request.method} {request.url.path} status={response.status_code}")
        response.headers["X-Request-ID"] = req_id
        return response
    except Exception:
        log.exception(f"request={req_id} failed")
        raise

@app.post("/label-detection-api", response_model=APIResponse)
async def ocr(file: UploadFile = File(...)):
    if file.content_type not in ALLOWED_CT:
        raise HTTPException(status_code=415, detail="Upload PNG/JPEG/TIFF/BMP")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty file")
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File too large")

    log.info("Image received. Starting analysis")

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

        enhancer = SmartTextEnhancer()
        img_enhanced = enhancer.enhance_text(img)
        log.info("Image prepared for text reading")
        # cv2.imwrite("enhanced_image.png", img_enhanced)

        try:
            extracted_text = extract_product_label_text(img_enhanced)
            print(extracted_text)
        except Exception as e:
            log.error(f"Couldn't read text from image: {e}")
            raise HTTPException(status_code=500, detail="Text reading failed")

        formatted_text = format_product_label_output(extracted_text)
        log.info("Text extracted from label")

        try:
            parsed = parseFoodLabel(formatted_text or "")
        except Exception as e:
            log.warning(f"Label parsing issue: {e}")
            parsed = {"INGREDIENTS": [], "NUTRITION_FACTS": [], "SERVING_SIZE": []}

        log.info("Label content identified")

        ing = parsed.get("INGREDIENTS", []) or []
        nut = parsed.get("NUTRITION_FACTS", []) or []
        srv = parsed.get("SERVING_SIZE", []) or []
        ner_input = "\n".join(ing + nut + srv).strip()
        hits = detectSeedOilsHybrid(ner_input, parsed)
        seed_oil_names = sorted({h.get("canonical") for h in hits if h.get("canonical")}) or ["No seed oils present in this product label."]

        if seed_oil_names and seed_oil_names != ["No seed oils present in this product label."]:
            log.info("Oils found: " + ", ".join(seed_oil_names))
        else:
            log.info("Clean label: No seed oils found")

        return APIResponse(seed_oils=seed_oil_names)

    except HTTPException:
        raise
    except Exception:
        log.exception("Analysis failed")
        raise HTTPException(status_code=500, detail="Analysis failed")

@app.on_event("startup")
def warmup():
    try:
        from services.AWS_Textract import get_ocr_status, extract_product_label_text
        import numpy as np
        dummy = np.ones((2,2,3), dtype=np.uint8) * 255
        try:
            extract_product_label_text(dummy)
            log.info("OCR ready")
        except Exception as e:
            log.warning(f"OCR partial: {e}")
        status = get_ocr_status()
        log.info(f"OCR status: {status}")
    except Exception as e:
        log.warning(f"OCR warmup skipped: {e}")

    try:
        # AliasBuster stats
        from NER.AliasBuster import getOilStatistics, detectSeedOilsLlmGlobal
        stats = getOilStatistics()
        oils = stats.get("seed_oils_count")
        log.info(f"Seed oil database loaded: {oils} oils")

        # LLM connectivity check with a minimal prompt
        test_parsed = {"INGREDIENTS": ["sunflower oil"], "NUTRITION_FACTS": [], "SERVING_SIZE": []}
        names = detectSeedOilsLlmGlobal(test_parsed, "INGREDIENTS: sunflower oil")
        if isinstance(names, list):
            log.info("AI service ready")
        else:
            log.warning("AI service check returned unexpected response")
    except Exception as e:
        log.warning(f"AI warmup skipped: {e}")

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