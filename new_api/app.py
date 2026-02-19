from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse
from PIL import Image
import torch
import torch.nn.functional as F
from transformers import CLIPProcessor, CLIPModel, ViTImageProcessor, ViTForImageClassification
import logging
from typing import Dict, Tuple
import time
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor

# Extra imports for integrated routing
import os
import sys
import uuid
import tempfile
import numpy as np
import cv2

from pydantic import BaseModel, AnyUrl, UrlConstraints
from typing import Annotated

from async_fetch import fetch_image_from_url

# Ensure pipeline roots are importable
BASE_DIR = os.path.dirname(__file__)
LABEL_PIPE_ROOT = os.path.join(BASE_DIR, "Label_Analysis_Pipeline")
MENU_PIPE_ROOT = os.path.join(BASE_DIR, "Menu_analysis_pipleline")
for p in (LABEL_PIPE_ROOT, MENU_PIPE_ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)

class AnalyzeUrlRequest(BaseModel):
    url: Annotated[AnyUrl, UrlConstraints(allowed_schemes=['http', 'https', 's3'])]

# FastAPI app
app = FastAPI(title="Integrated Image Analysis API")

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 20 * 1024 * 1024  # 20MB
MAX_PIXELS = 100_000_000  # 100MP
MAX_DIMENSION = 8000  # 8K max dimension

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
WORKERS = 3

LABELS = ["food", "menu", "label", "other"]

MODELS_CONFIG = {
    "clip_large": {"model_name": "openai/clip-vit-large-patch14", "weight": 0.5},
    "clip_base": {"model_name": "openai/clip-vit-base-patch32", "weight": 0.3},
    "vit_imagenet": {"model_name": "google/vit-base-patch16-224", "weight": 0.2},
}

CLIP_PROMPTS = {
    "food": [
        "a photo of food on a plate",
        "a picture of a delicious meal",
        "cooked food ready to eat",
        "a dish of prepared food",
    ],
    "menu": [
        "a restaurant menu card",
        "a printed food menu",
        "a menu with food items and prices",
        "a dining menu board",
    ],
    "label": [
        "a product nutrition label",
        "food packaging with ingredients",
        "a product information label",
        "nutrition facts on packaging",
    ],
    "other": [
        "a random photograph",
        "an unrelated image",
        "not food related content",
        "a general object",
    ],
}

LABEL_MESSAGES = {
    "food": "The image uploaded is a food image.",
    "menu": "The image uploaded is a Menu card.",
    "label": "The image uploaded is a product label.",
    "other": "The image uploaded is not relevant. Please upload an appropriate image.",
}

class ImageClassifier:
    def __init__(self):
        self.device = DEVICE
        self.models = {}
        self.processors = {}
        self.executor = ThreadPoolExecutor(max_workers=WORKERS)
        self.load_models()

    def load_models(self):
        logger.info(f"Loading models on device: {self.device}")

        def load_clip(model_name):
            model = CLIPModel.from_pretrained(model_name).to(
                self.device, dtype=torch.float16 if self.device == "cuda" else torch.float32
            )
            processor = CLIPProcessor.from_pretrained(model_name)
            return model, processor

        def load_vit(model_name):
            model = ViTForImageClassification.from_pretrained(model_name).to(
                self.device, dtype=torch.float16 if self.device == "cuda" else torch.float32
            )
            processor = ViTImageProcessor.from_pretrained(model_name)
            return model, processor

        try:
            self.models["clip_large"], self.processors["clip_large"] = load_clip("openai/clip-vit-large-patch14")
            logger.info("CLIP Large loaded successfully")
        except Exception as e:
            logger.error(f"CLIP Large failed to load: {e}")

        try:
            self.models["clip_base"], self.processors["clip_base"] = load_clip("openai/clip-vit-base-patch32")
            logger.info("CLIP Base loaded successfully")
        except Exception as e:
            logger.error(f"CLIP Base failed to load: {e}")

        try:
            self.models["vit_imagenet"], self.processors["vit_imagenet"] = load_vit("google/vit-base-patch16-224")
            logger.info("ViT ImageNet loaded successfully")
        except Exception as e:
            logger.error(f"ViT ImageNet failed to load: {e}")

    @torch.no_grad()
    def classify_with_clip(self, image: Image.Image, model_key: str) -> Tuple[Dict[str, float], float]:
        if model_key not in self.models:
            return {}, 0.0

        start = time.time()
        model = self.models[model_key]
        processor = self.processors[model_key]

        all_prompts = []
        label_indices = {}
        for label in LABELS:
            start_idx = len(all_prompts)
            all_prompts.extend(CLIP_PROMPTS[label])
            label_indices[label] = (start_idx, len(all_prompts))

        inputs = processor(text=all_prompts, images=image, return_tensors="pt", padding=True).to(self.device)
        outputs = model(**inputs)

        image_embeds = outputs.image_embeds / outputs.image_embeds.norm(p=2, dim=-1, keepdim=True)
        text_embeds = outputs.text_embeds / outputs.text_embeds.norm(p=2, dim=-1, keepdim=True)

        similarities = (image_embeds @ text_embeds.t()).squeeze(0)

        label_scores = {}
        for label, (start_idx, end_idx) in label_indices.items():
            label_scores[label] = similarities[start_idx:end_idx].mean().item()

        scores_tensor = torch.tensor(list(label_scores.values()))
        probs = F.softmax(scores_tensor * 100, dim=0)

        elapsed = time.time() - start
        return {label: float(prob) for label, prob in zip(LABELS, probs)}, elapsed

    @torch.no_grad()
    def classify_with_vit_imagenet(self, image: Image.Image) -> Tuple[Dict[str, float], float]:
        if "vit_imagenet" not in self.models:
            return {}, 0.0
        start = time.time()
        model = self.models["vit_imagenet"]
        processor = self.processors["vit_imagenet"]
        inputs = processor(images=image, return_tensors="pt").to(self.device)
        outputs = model(**inputs)
        probs = F.softmax(outputs.logits, dim=-1)
        top5_probs, top5_indices = torch.topk(probs, 5)
        food_score, other_score = 0.0, 0.0
        food_related_ranges = [(924, 969), (950, 969)]
        for prob, idx in zip(top5_probs[0], top5_indices[0]):
            idx_val = idx.item()
            prob_val = prob.item()
            if any(start <= idx_val <= end for start, end in food_related_ranges):
                food_score += prob_val
            else:
                other_score += prob_val
        total = food_score + other_score
        if total > 0:
            food_score /= total
            other_score /= total
        result = {
            "food": food_score * 0.8,
            "menu": 0.1,
            "label": 0.1,
            "other": other_score * 0.8 + 0.2,
        }
        elapsed = time.time() - start
        return result, elapsed

    def classify_image(self, image: Image.Image) -> Tuple[str, Dict[str, float], Dict[str, float]]:
        logger.info("Starting image classification with ensemble models")
        
        futures = {
            "clip_large": self.executor.submit(self.classify_with_clip, image, "clip_large"),
            "clip_base": self.executor.submit(self.classify_with_clip, image, "clip_base"),
            "vit_imagenet": self.executor.submit(self.classify_with_vit_imagenet, image),
        }

        model_predictions = {}
        model_times = {}
        for model_key, future in futures.items():
            try:
                preds, elapsed = future.result()
                model_predictions[model_key] = preds
                model_times[model_key] = elapsed
                logger.info(f"{model_key} classification completed in {elapsed:.2f}s")
            except Exception as e:
                logger.error(f"{model_key} classification failed: {e}")

        ensemble_scores = {label: 0.0 for label in LABELS}
        total_weight = 0.0
        for model_key, predictions in model_predictions.items():
            if predictions and model_key in MODELS_CONFIG:
                weight = MODELS_CONFIG[model_key]["weight"]
                total_weight += weight
                for label in LABELS:
                    ensemble_scores[label] += predictions.get(label, 0.0) * weight

        if total_weight > 0:
            ensemble_scores = {k: v / total_weight for k, v in ensemble_scores.items()}

        final_label = max(ensemble_scores.items(), key=lambda x: x[1])[0]
        logger.info(f"Final classification: {final_label} with confidence {ensemble_scores[final_label]:.3f}")
        
        return final_label, ensemble_scores, model_times

classifier = ImageClassifier()

# ---------------- Helpers for routing to pipelines ----------------

def _cv2_from_bytes(data: bytes):
    nparr = np.frombuffer(data, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_UNCHANGED)
    if img is None:
        raise HTTPException(status_code=400, detail="Invalid image file")
    if len(img.shape) == 3 and img.shape[2] == 4:
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
    elif len(img.shape) == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    return img

def _ocr_sections_to_blocks(ocr_result: Dict[str, dict]):
    blocks = []
    for sec in ocr_result.get("sections", []) or []:
        title = (sec.get("title") or "").strip()
        lines = [title] if title else []
        lines.extend(sec.get("content", []) or [])
        text = "\n".join(ln for ln in lines if ln and ln.strip())
        if text:
            blocks.append({"title": title or "Menu Items", "text": text})
    return blocks

# Label pipeline core
def _run_label_pipeline(contents: bytes):
    logger.info("Starting Label Analysis Pipeline")
    
    try:
        from Label_Analysis_Pipeline.services.TextPreprocess import SmartTextEnhancer
        from Label_Analysis_Pipeline.services.AWS_Textract import extract_product_label_text, format_product_label_output
        from Label_Analysis_Pipeline.services.LableParse import parseFoodLabel
        from Label_Analysis_Pipeline.NER.AliasBuster import detectSeedOilsHybrid

        logger.info("Label pipeline: Converting image bytes to OpenCV format")
        img_cv = _cv2_from_bytes(contents)

        h, w = img_cv.shape[:2]
        logger.info(f"Label pipeline: Original image dimensions: {w}x{h}")
        
        MAX_SIDE = 2500
        if max(h, w) > MAX_SIDE:
            scale = MAX_SIDE / float(max(h, w))
            img_cv = cv2.resize(img_cv, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
            logger.info(f"Label pipeline: Resized image to: {int(w * scale)}x{int(h * scale)}")

        logger.info("Label pipeline: Enhancing image for better OCR")
        enhancer = SmartTextEnhancer()
        img_enhanced = enhancer.enhance_text(img_cv)

        logger.info("Label pipeline: Extracting text using AWS Textract")
        extracted_text = extract_product_label_text(img_enhanced)
        formatted_text = format_product_label_output(extracted_text)
        logger.info(f"Label pipeline: Extracted {len(formatted_text or '')} characters of text")

        logger.info("Label pipeline: Parsing food label structure")
        try:
            parsed = parseFoodLabel(formatted_text or "")
            logger.info("Label pipeline: Successfully parsed label structure")
        except Exception as e:
            logger.warning(f"Label pipeline: Label parsing failed, using defaults: {e}")
            parsed = {"INGREDIENTS": [], "NUTRITION_FACTS": [], "SERVING_SIZE": []}

        logger.info("Label pipeline: Running seed oil detection")
        ing = parsed.get("INGREDIENTS", []) or []
        nut = parsed.get("NUTRITION_FACTS", []) or []
        srv = parsed.get("SERVING_SIZE", []) or []
        ner_input = "\n".join(ing + nut + srv).strip()
        hits = detectSeedOilsHybrid(ner_input, parsed)
        seed_oil_names = sorted({h.get("canonical") for h in hits if h.get("canonical")}) or ["No seed oils present in this product label."]
        
        if seed_oil_names != ["No seed oils present in this product label."]:
            logger.info(f"Label pipeline: Found seed oils: {', '.join(seed_oil_names)}")
        else:
            logger.info("Label pipeline: No seed oils detected - clean label")

        logger.info("Label pipeline: Analysis completed successfully")
        return {
            "seed_oils": seed_oil_names
        }

    except Exception as e:
        logger.error(f"Label pipeline failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Label analysis pipeline failed: {str(e)}")

# Menu pipeline core
def _run_menu_pipeline(contents: bytes, filename: str):
    logger.info("Starting Menu Analysis Pipeline")
    
    try:
        from Menu_analysis_pipleline.services.LayoutOCR import MenuExtractor
        from Menu_analysis_pipleline.services.DishExtractor import parse_menu_slim
        from Menu_analysis_pipleline.services.IntelligenceSystem import enrich_menu_with_llm
        from Menu_analysis_pipleline.services.Oil_Inference import process_menu_for_oil_analysis

        suffix = os.path.splitext(filename)[1] or ".png"
        logger.info(f"Menu pipeline: Creating temporary file with suffix {suffix}")
        
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(contents)
            tmp_path = tmp.name

        try:
            logger.info("Menu pipeline: Initializing menu extractor")
            extractor = MenuExtractor()
            
            logger.info("Menu pipeline: Performing OCR extraction")
            ocr_result = extractor.extract_menu(tmp_path)
            
            if not (ocr_result and ocr_result.get("success")):
                error_msg = ocr_result.get('error', 'Unknown error') if ocr_result else 'Unknown error'
                logger.error(f"Menu pipeline: OCR failed - {error_msg}")
                raise HTTPException(status_code=422, detail=f"OCR failed: {error_msg}")

            logger.info("Menu pipeline: Converting OCR sections to text blocks")
            blocks = _ocr_sections_to_blocks(ocr_result)
            if not blocks:
                logger.error("Menu pipeline: No text blocks found after OCR")
                raise HTTPException(status_code=422, detail="No OCR text blocks to parse")

            logger.info(f"Menu pipeline: Found {len(blocks)} text blocks for processing")

            logger.info("Menu pipeline: Parsing menu items")
            parsed_menu_data = parse_menu_slim(blocks)
            
            logger.info("Menu pipeline: Enriching menu with LLM analysis")
            enriched_menu_data = enrich_menu_with_llm(parsed_menu_data)
            
            logger.info("Menu pipeline: Performing oil analysis")
            llm_oil_analysis = process_menu_for_oil_analysis(enriched_menu_data)

            total_sections = len(llm_oil_analysis.get("sections", []))
            total_items = sum(len(section.get("items", [])) for section in llm_oil_analysis.get("sections", []))
            
            logger.info(f"Menu pipeline: Analysis completed - {total_sections} sections, {total_items} total items")

            return {
                "restaurant_type": llm_oil_analysis.get("restaurant_type", "unknown"),
                "sections": llm_oil_analysis.get("sections", [])
            }
            
        finally:
            try:
                os.remove(tmp_path)
                logger.info("Menu pipeline: Cleaned up temporary file")
            except Exception as e:
                logger.warning(f"Menu pipeline: Failed to remove temp file: {e}")
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Menu pipeline failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Menu analysis pipeline failed: {str(e)}")

# ---------------- Analyze by URL endpoint ----------------

@app.post("/analyze-image-url")
async def analyze_image_url(req: AnalyzeUrlRequest):
    start_time = time.time()
    try:
        url_str = str(req.url)
        contents, content_type, filename = await fetch_image_from_url(url_str, max_bytes=MAX_FILE_SIZE)
    except Exception as e:
        logger.error(f"Download failed: {e}")
        raise HTTPException(status_code=400, detail=f"Download failed: {str(e)}")

    if content_type not in ["image/jpeg", "image/png", "image/webp", "image/jpg", "image/pjpeg", "image/x-png", "application/octet-stream"]:
        logger.warning(f"Unexpected Content-Type: {content_type}; proceeding with best effort")

    try:
        image = Image.open(BytesIO(contents)).convert("RGB")
        width, height = image.size
        if width * height > MAX_PIXELS:
            raise HTTPException(status_code=413, detail="Image resolution too high")
        logger.info(f"URL image loaded: {filename} {width}x{height} ({len(contents)} bytes)")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Invalid image from URL: {e}")
        raise HTTPException(status_code=400, detail="Invalid image file")

    classification_start = time.time()
    final_label, ensemble_scores, model_times = classifier.classify_image(image)
    logger.info(f"URL image classified as '{final_label}' in {time.time()-classification_start:.2f}s")

    pipeline_start = time.time()
    try:
        if final_label == "label":
            pipeline_resp = _run_label_pipeline(contents)
        elif final_label == "menu":
            pipeline_resp = _run_menu_pipeline(contents, filename or "menu.png")
        elif final_label == "food":
            pipeline_resp = {"message": "Food image detected. No downstream pipeline executed."}
        else:
            pipeline_resp = {"message": "Image not recognized as food, menu, or label"}
        pipeline_time = time.time() - pipeline_start
        total_time = time.time() - start_time
        return {
            "image_type": LABEL_MESSAGES.get(final_label, final_label),
            "pipeline": final_label if final_label in ("label", "menu", "food") else "other",
            "pipeline_response": pipeline_resp,
            # "scores": ensemble_scores,
            "time_taken_pipeline": round(pipeline_time, 2),
            "time_taken_total": round(total_time, 2),
            # "source": {"type": "url", "filename": filename, "content_type": content_type}
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Pipeline execution failed (url): {e}")
        pipeline_time = time.time() - pipeline_start
        total_time = time.time() - start_time
        return {
            "image_type": LABEL_MESSAGES.get(final_label, final_label),
            "pipeline": "error",
            "pipeline_response": {"error": str(e), "message": "Pipeline execution failed"},
            # "scores": ensemble_scores,
            "time_taken_pipeline": round(pipeline_time, 2),
            "time_taken_total": round(total_time, 2),
            # "source": {"type": "url", "filename": filename, "content_type": content_type}
        }

@app.get("/health")
async def health_check():
    try:
        loaded_models = list(classifier.models.keys())
        if not loaded_models:
            return JSONResponse(
                status_code=503,
                content={"status": "unhealthy", "reason": "No models loaded"}
            )

        clip_models = [k for k in loaded_models if k.startswith("clip")]
        if not clip_models:
            return JSONResponse(
                status_code=503,
                content={"status": "unhealthy", "reason": "No CLIP models available"}
            )

        pipeline_status = {}
        try:
            from Label_Analysis_Pipeline.services.TextPreprocess import SmartTextEnhancer
            pipeline_status["label_pipeline"] = "available"
        except ImportError as e:
            pipeline_status["label_pipeline"] = f"unavailable: {str(e)}"
        
        try:
            from Menu_analysis_pipleline.services.LayoutOCR import MenuExtractor
            pipeline_status["menu_pipeline"] = "available"
        except ImportError as e:
            pipeline_status["menu_pipeline"] = f"unavailable: {str(e)}"

        return {
            "status": "healthy",
            "device": DEVICE,
            "models_loaded": len(loaded_models),
            "available_models": loaded_models,
            "pipelines": pipeline_status,
        }
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return JSONResponse(
            status_code=503,
            content={"status": "unhealthy", "reason": str(e)}
        )

@app.get("/")
async def root():
    return {
        "message": "Integrated Image Analysis API",
        "version": "2.0",
        "endpoints": {
            "analyze_image_url": "/analyze-image-url - Analyze using http(s)/s3 URL",
            "health": "/health - Health check"
        },
        "supported_types": ["food", "menu", "label", "other"],
        "device": DEVICE,
        "models": list(classifier.models.keys()) if classifier.models else []
    }
    
from botocore.config import Config
import aioboto3

@app.get("/aws-debug")
async def aws_debug():
    try:
        session = aioboto3.Session()
        async with session.client("sts", region_name=os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or "us-east-1",
                                  config=Config(retries={"max_attempts": 2})) as sts:
            ident = await sts.get_caller_identity()
        return {"ok": True, "identity": ident, "region": os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION")}
    except Exception as e:
        return {"ok": False, "error": str(e), "env": {
            "AWS_PROFILE": os.getenv("AWS_PROFILE"),
            "AWS_REGION": os.getenv("AWS_REGION"),
            "AWS_DEFAULT_REGION": os.getenv("AWS_DEFAULT_REGION"),
        }}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)