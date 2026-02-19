import os
import sys
import time
import logging
from typing import Optional, List, Dict, Any
import cv2
import numpy as np
import boto3
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError
from botocore.config import Config
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from dotenv import load_dotenv
from doctr.io import DocumentFile
from doctr.models import ocr_predictor
from utils.config import Settings

settings = Settings()
load_dotenv()

class ProductionFormatter(logging.Formatter):
    def format(self, record):
        log_format = "%(asctime)s | %(levelname)-8s | %(name)s | %(funcName)s:%(lineno)d | %(message)s"
        formatter = logging.Formatter(log_format, datefmt="%Y-%m-%d %H:%M:%S")
        return formatter.format(record)

logger = logging.getLogger(__name__)
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(ProductionFormatter())
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False

DET_ARCH = settings.DET_ARCH
RECO_ARCH = settings.RECO_ARCH
DEVICE = settings.DEVICE
TEXTRACT_TIMEOUT = settings.TEXTRACT_TIMEOUT
DOCTR_TIMEOUT = settings.DOCTR_TIMEOUT
MIN_CONFIDENCE_THRESHOLD = settings.MIN_CONFIDENCE_THRESHOLD
TEXTRACT_SYNC_MAX_BYTES = settings.TEXTRACT_SYNC_MAX_BYTES
TEXTRACT_FAILURE_THRESHOLD = settings.TEXTRACT_FAILURE_THRESHOLD
TEXTRACT_RESET_TIMEOUT = settings.TEXTRACT_RESET_TIMEOUT

def _ensure_rgb_uint8(img: np.ndarray) -> np.ndarray:

    if img is None:
        raise ValueError("img is None")
    
    if img.ndim == 2:
        rgb = cv2.cvtColor(img, cv2.COLOR_GRAY2RGB)
    elif img.shape[2] == 3:
        rgb = img
    elif img.shape[2] == 4:
        rgb = cv2.cvtColor(img, cv2.COLOR_RGBA2RGB)
    else:
        raise ValueError("Unsupported image shape for OCR")
    
    # Ensure uint8 format
    if rgb.dtype != np.uint8:
        rgb = np.clip(rgb, 0, 255).astype(np.uint8)
    
    # Make array contiguous for better performance
    return np.ascontiguousarray(rgb)

def _encode_jpeg_under_limit(img_rgb: np.ndarray, target_bytes: int = TEXTRACT_SYNC_MAX_BYTES) -> Optional[bytes]:

    h, w = img_rgb.shape[:2]
    
    # Quality settings - start high, go lower if needed
    quality_list = [95, 85, 75, 65, 55, 45, 35, 25]
    # Scale factors - try full size first, then reduce
    scale_factors = [1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4]

    for s in scale_factors:
        if s < 1.0:
            new_w, new_h = max(64, int(w * s)), max(64, int(h * s))
            resized = cv2.resize(img_rgb, (new_w, new_h), interpolation=cv2.INTER_AREA)
        else:
            resized = img_rgb
            
        bgr = cv2.cvtColor(resized, cv2.COLOR_RGB2BGR)
        
        for q in quality_list:
            ok, buf = cv2.imencode(".jpg", bgr, [int(cv2.IMWRITE_JPEG_QUALITY), q])
            if not ok:
                continue
                
            data = buf.tobytes()
            if len(data) <= target_bytes:
                logger.info(f"Image compressed | Scale: {s:.2f} | Quality: {q} | Size: {len(data)} bytes")
                return data
                
    logger.warning("Failed to compress image within size limit")
    return None

def _encode_png(img_rgb: np.ndarray) -> Optional[bytes]:
    ok, buf = cv2.imencode(".png", cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR))
    return buf.tobytes() if ok else None

class CircuitBreaker:
    def __init__(self, failure_threshold: int, reset_timeout: int):
        self.failure_threshold = failure_threshold
        self.reset_timeout = reset_timeout
        self.failure_count = 0
        self.last_failure_time = None
        self.state = "CLOSED"

    def call(self, func, *args, **kwargs):
        if self.state == "OPEN":
            if time.time() - self.last_failure_time > self.reset_timeout:
                self.state = "HALF_OPEN"
                logger.info("Circuit breaker moving to HALF_OPEN state")
            else:
                logger.warning("Circuit breaker is OPEN | Skipping AWS Textract")
                return None

        try:
            result = func(*args, **kwargs)
            if self.state == "HALF_OPEN":
                self.state = "CLOSED"
                self.failure_count = 0
                logger.info("Circuit breaker reset to CLOSED state")
            return result
        except Exception as e:
            self.failure_count += 1
            self.last_failure_time = time.time()
            
            if self.failure_count >= self.failure_threshold:
                self.state = "OPEN"
                logger.error(f"Circuit breaker opened after {self.failure_count} failures")
            
            raise e

def _sort_blocks_by_reading_order(blocks):
    """Sort blocks in natural reading order (top to bottom, left to right)"""
    sorted_blocks = []
    
    for block in blocks:
        y_pos = 0
        x_pos = 0
        
        if 'Geometry' in block:
            bbox = block['Geometry'].get('BoundingBox', {})
            y_pos = bbox.get('Top', 0)
            x_pos = bbox.get('Left', 0)
        
        sorted_blocks.append({
            'block': block,
            'y_pos': y_pos,
            'x_pos': x_pos
        })
    
    # Sort by Y position first (top to bottom), then X position (left to right)
    sorted_blocks.sort(key=lambda x: (round(x['y_pos'] * 100), x['x_pos']))
    return [item['block'] for item in sorted_blocks]

class OCRProcessor:
    def __init__(self):
        self.textract_client = None
        self.textract_available = False
        self.doctr_predictor = None
        self.circuit_breaker = CircuitBreaker(TEXTRACT_FAILURE_THRESHOLD, TEXTRACT_RESET_TIMEOUT)

        self.region = os.getenv("AWS_DEFAULT_REGION") or os.getenv("AWS_REGION") or "us-east-1"
        self._init_aws_textract()

    def _init_aws_textract(self):
        try:
            aws_access_key = os.getenv("AWS_ACCESS_KEY_ID")
            aws_secret_key = os.getenv("AWS_SECRET_ACCESS_KEY")
            aws_session_token = os.getenv("AWS_SESSION_TOKEN")

            if not aws_access_key or not aws_secret_key:
                logger.error("AWS Textract initialization failed | Missing AWS credentials")
                self.textract_available = False
                return

            boto3_config = Config(
                region_name=self.region,
                retries={'max_attempts': 2, 'mode': 'adaptive'},
                max_pool_connections=10,
                connect_timeout=10,
                read_timeout=TEXTRACT_TIMEOUT
            )

            session_config: Dict[str, str] = {
                "aws_access_key_id": aws_access_key,
                "aws_secret_access_key": aws_secret_key,
            }
            if aws_session_token:
                session_config["aws_session_token"] = aws_session_token

            self.textract_client = boto3.client("textract", config=boto3_config, **session_config)
            logger.info(f"AWS Textract client initialized successfully | Region: {self.region}")
            self.textract_available = True
            
        except (NoCredentialsError, BotoCoreError) as e:
            logger.error(f"AWS Textract initialization failed | Error: {e}")
            self.textract_available = False
            self.textract_client = None
        except Exception as e:
            logger.error(f"AWS Textract initialization failed | Unexpected error: {e}")
            self.textract_available = False
            self.textract_client = None

    def _textract_detect_text(self, image_bytes: bytes):
        """Internal method for actual Textract API call"""
        return self.textract_client.detect_document_text(
            Document={"Bytes": image_bytes}
        )

    def extract_text_textract(self, image_bytes: bytes) -> Optional[str]:
        """Extract ALL text using AWS Textract - no filtering or corrections"""
        if not self.textract_available or not self.textract_client:
            logger.warning("AWS Textract unavailable | Client not initialized")
            return None
            
        if not image_bytes:
            logger.warning("AWS Textract failed | Empty image bytes")
            return None
            
        if len(image_bytes) > TEXTRACT_SYNC_MAX_BYTES:
            logger.warning(f"AWS Textract failed | Image size {len(image_bytes)} bytes exceeds limit")
            return None

        try:
            logger.info(f"Starting AWS Textract OCR | Image size: {len(image_bytes)} bytes")
            start = time.perf_counter()

            response = self.circuit_breaker.call(
                lambda: self._textract_detect_text(image_bytes)
            )
            
            if response is None:
                return None

            blocks = response.get("Blocks", [])
            sorted_blocks = _sort_blocks_by_reading_order(blocks)

            # Extract ALL text without any filtering
            lines: List[str] = []
            for block in sorted_blocks:
                if block.get("BlockType") == "LINE":
                    text = (block.get("Text") or "").strip()
                    confidence = float(block.get("Confidence") or 0)
                    
                    # Only skip completely empty text or very low confidence garbage
                    if text and confidence >= 1.0:  # Very low threshold
                        lines.append(text)

            elapsed = time.perf_counter() - start
            logger.info(f"AWS Textract completed | Lines: {len(lines)} | Duration: {elapsed:.2f}s")
            
            # Return raw text with minimal processing
            return "\n".join(lines) if lines else None

        except ClientError as e:
            error_code = e.response.get("Error", {}).get("Code", "")
            error_message = e.response.get("Error", {}).get("Message", "")
            logger.error(f"AWS Textract failed | {error_code}: {error_message}")
            return None
        except Exception as e:
            logger.error(f"AWS Textract failed | Unexpected error: {e}")
            return None

    def _get_doctr_predictor(self):
        """Load DocTR predictor if not already loaded"""
        if self.doctr_predictor is None:
            try:
                logger.info("Loading DocTR predictor")
                start = time.perf_counter()
                self.doctr_predictor = ocr_predictor(
                    det_arch=DET_ARCH,
                    reco_arch=RECO_ARCH,
                    pretrained=True,
                    assume_straight_pages=False,
                    straighten_pages=True,
                    preserve_aspect_ratio=True,
                    symmetric_pad=True,
                ).to(DEVICE)
                elapsed = time.perf_counter() - start
                logger.info(f"DocTR predictor loaded | Duration: {elapsed:.2f}s")
            except Exception as e:
                logger.error(f"DocTR predictor loading failed | Error: {e}")
                raise RuntimeError(f"Failed to load DocTR predictor: {e}")
        return self.doctr_predictor

    def extract_text_doctr(self, img: np.ndarray) -> str:
        """Extract ALL text using DocTR - no filtering or corrections"""
        logger.info("Starting DocTR OCR")
        start = time.perf_counter()
        
        try:
            rgb = _ensure_rgb_uint8(img)

            # Create document
            try:
                doc = DocumentFile.from_images([rgb])
            except Exception:
                png_bytes = _encode_png(rgb)
                if not png_bytes:
                    raise RuntimeError("Failed to encode image for DocTR")
                doc = DocumentFile.from_images([png_bytes])

            predictor = self._get_doctr_predictor()

            # Run OCR with timeout
            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(predictor, doc)
                try:
                    result = future.result(timeout=DOCTR_TIMEOUT)
                except TimeoutError:
                    raise RuntimeError(f"DocTR timeout after {DOCTR_TIMEOUT}s")

            # Extract ALL text elements in reading order
            all_elements = []
            
            for page in result.pages:
                for block in page.blocks:
                    block_bbox = block.geometry
                    block_y = (block_bbox[0][1] + block_bbox[1][1]) / 2
                    
                    for line in block.lines:
                        line_bbox = line.geometry
                        line_y = (line_bbox[0][1] + line_bbox[1][1]) / 2
                        line_x = line_bbox[0][0]
                        
                        # Collect ALL words - no filtering
                        words = []
                        for w in line.words:
                            word_text = w.value.strip()
                            if word_text:  # Only skip completely empty
                                words.append(word_text)
                        
                        if words:
                            line_text = " ".join(words)
                            all_elements.append({
                                'text': line_text,
                                'y': line_y,
                                'x': line_x,
                                'block_y': block_y
                            })
            
            # Sort in reading order
            all_elements.sort(key=lambda x: (round(x['block_y'] * 1000), round(x['y'] * 1000), x['x']))
            
            # Extract text lines
            text_lines = [elem['text'] for elem in all_elements]
            raw_text = "\n".join(text_lines)

            elapsed = time.perf_counter() - start
            logger.info(f"DocTR completed | Duration: {elapsed:.2f}s")
            return raw_text

        except Exception as e:
            elapsed = time.perf_counter() - start
            logger.error(f"DocTR processing failed | Duration: {elapsed:.2f}s | Error: {e}")
            raise RuntimeError(f"DocTR processing failed: {e}")

    def extract_product_label_text(self, img: np.ndarray, image_bytes: Optional[bytes] = None) -> str:

        try:
            rgb = _ensure_rgb_uint8(img)
            
            # Prepare image bytes for Textract if not provided
            if image_bytes is None:
                image_bytes = _encode_jpeg_under_limit(rgb, target_bytes=TEXTRACT_SYNC_MAX_BYTES)
                if not image_bytes:
                    logger.warning("Image compression failed | Cannot use AWS Textract")

            # Try AWS Textract first 
            if (self.textract_client and 
                self.textract_available and 
                image_bytes and 
                len(image_bytes) <= TEXTRACT_SYNC_MAX_BYTES and
                self.circuit_breaker.state != "OPEN"):
                
                textract_result = self.extract_text_textract(image_bytes)
                if textract_result and textract_result.strip():
                    logger.info("OCR completed using AWS Textract (primary)")
                    return textract_result
                else:
                    logger.info("AWS Textract returned empty | Falling back to DocTR")
            else:
                logger.info(f"AWS Textract unavailable | Circuit: {self.circuit_breaker.state} | Using DocTR")

            # Fallback to DocTR
            doctr_result = self.extract_text_doctr(rgb)
            if not doctr_result or not doctr_result.strip():
                raise RuntimeError("Both AWS Textract and DocTR failed to extract text")
            
            logger.info("OCR completed using DocTR (fallback)")
            return doctr_result

        except Exception as e:
            logger.error(f"All OCR methods failed | Error: {e}")
            raise RuntimeError(f"OCR processing failed: {e}")

    def get_ocr_status(self) -> Dict[str, Any]:
        """Get current OCR system status"""
        return {
            "textract_available": self.textract_available,
            "textract_circuit_breaker_state": self.circuit_breaker.state,
            "textract_failure_count": self.circuit_breaker.failure_count,
            "doctr_loaded": self.doctr_predictor is not None,
            "device": str(DEVICE),
            "primary_ocr": "AWS Textract",
            "fallback_ocr": "DocTR"
        }

# Global instance
_ocr_processor: Optional[OCRProcessor] = None

def get_ocr_processor() -> OCRProcessor:
    global _ocr_processor
    if _ocr_processor is None:
        _ocr_processor = OCRProcessor()
    return _ocr_processor

def extract_product_label_text(img: np.ndarray, image_bytes: Optional[bytes] = None) -> str:
    return get_ocr_processor().extract_product_label_text(img, image_bytes)

def get_ocr_status() -> Dict[str, Any]:
    return get_ocr_processor().get_ocr_status()

def format_product_label_output(text: str) -> str:
    if not text or not text.strip():
        return "No text detected in product label."
    return text.strip()

def main():
    logger.info("OCR Processor ready - use extract_product_label_text() with your enhanced image")

if __name__ == "__main__":
    main()