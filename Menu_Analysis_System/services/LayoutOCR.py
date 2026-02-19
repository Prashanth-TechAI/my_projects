import os
import cv2
import boto3
import logging
import json
import traceback
import time
import re
import sys
import numpy as np
from io import BytesIO
from PIL import Image, ImageOps
from dotenv import load_dotenv
from botocore.exceptions import ClientError, NoCredentialsError
from huggingface_hub import hf_hub_download
from doclayout_yolo import YOLOv10
import torch
from typing import List, Dict, Any, Optional
from configs.config import Settings     
from doctr.io import DocumentFile
from doctr.models import ocr_predictor

settings = Settings()

DOCTR_AVAILABLE = True
if not DOCTR_AVAILABLE:
    print("WARNING: DocTR not available. Only AWS Textract will be used.")
    
device = settings.device
MODEL_REPO = settings.MODEL_REPO
MODEL_FILE = settings.MODEL_FILE
YOLO_IMGSZ = settings.YOLO_IMGSZ
YOLO_CONF = settings.YOLO_CONF
CONFIDENCE_MIN = settings.CONFIDENCE_MIN
COLUMN_GAP_THRESHOLD = settings.COLUMN_GAP_THRESHOLD
SECTION_GAP_THRESHOLD = settings.SECTION_GAP_THRESHOLD
AWS_REGION = settings.AWS_REGION
USE_DOCTR_FALLBACK = settings.USE_DOCTR_FALLBACK
TEXTRACT_TIMEOUT = settings.TEXTRACT_TIMEOUT
DEVICE = settings.DEVICE
CLASS_MAP = settings.CLASS_MAP

print(f"Using device: {device}")

class MenuExtractor:
    def __init__(self, config_path: str = None):
        load_dotenv(config_path)
        self.MODEL_REPO = MODEL_REPO
        self.MODEL_FILE = MODEL_FILE
        self.YOLO_IMGSZ = YOLO_IMGSZ
        self.YOLO_CONF = YOLO_CONF
        self.CONFIDENCE_MIN = CONFIDENCE_MIN
        self.COLUMN_GAP_THRESHOLD = COLUMN_GAP_THRESHOLD
        self.SECTION_GAP_THRESHOLD = SECTION_GAP_THRESHOLD
        self.AWS_REGION = AWS_REGION
        self.USE_DOCTR_FALLBACK = USE_DOCTR_FALLBACK
        self.TEXTRACT_TIMEOUT = TEXTRACT_TIMEOUT
        self.DEVICE = DEVICE
        self.CLASS_MAP = CLASS_MAP
        self.model = None
        self.textract_client = None
        self.doctr_predictor = None
        self.logger = self._setup_logger()
        self.price_patterns = [
            r'^[₹$£€¢¥₩]+\s*\d+\.?\d*$',
            r'^\d+\s*[₹$£€¢¥₩]+$',
            r'^Rs\.?\s*\d+\.?\d*$',
            r'^\d+\.?\d*\s*Rs\.?$',
            r'^\d+\.?\d*$',
            r'^\d+\s*/\s*-?\s*$',
            r'^\d+\.?\d*\s*/-\s*$',
            r'^₹?\s*\d+\s*/-?\s*$',
            r'^\$\s*\d+\.?\d*$',
            r'^\d{1,4}$',
            r'^\d+\.\d{2}$',
            r'^\d+k$',
            r'^\d+K$',
            r'^[Rr][Ss]\.?\s*\d+',
            r'.*₹.*\d+',
            r'.*\$.*\d+',
            r'^\d+\s*only$',
            r'^\d+\s*[oO]nly$',
            r'^\d+\s*[₹$]$',
            r'^[₹$]\s*\d+\s*$',
            r'^\d+\s*INR$',
            r'^\d+\s*USD$',
            r'^\d+\s*EUR$',
            r'^\d+\s*GBP$',
            r'^\d+\.?\d*\s*per\s*',
            r'^\d+\s*cents?$',
            r'^\d+\s*paise$',
            r'^FREE$',
            r'^free$',
            r'^\d+\+$',
            r'^\d+\s*\+\s*$',
        ]
        
        self.compiled_price_patterns = [re.compile(pattern, re.IGNORECASE) for pattern in self.price_patterns]

    def _setup_logger(self) -> logging.Logger:
        logger = logging.getLogger("Layout_Aware_OCR")
        logger.setLevel(logging.INFO)
        
        if not logger.handlers:
            console_handler = logging.StreamHandler()
            console_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
            console_handler.setFormatter(console_formatter)
            logger.addHandler(console_handler)
        
        return logger

    def _initialize_model(self) -> bool:
        try:
            if self.model is None:
                self.logger.info("Loading DocLayout-YOLO model...")
                model_path = hf_hub_download(repo_id=self.MODEL_REPO, filename=self.MODEL_FILE)
                self.model = YOLOv10(model_path)
                self.model.to(self.DEVICE)
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
                self.logger.info(f"Model loaded on {self.DEVICE}")
            return True
        except Exception as e:
            self.logger.error(f"Model initialization failed: {str(e)}")
            return False

    def _initialize_textract(self) -> bool:
        try:
            if self.textract_client is None:
                self.textract_client = boto3.client(
                    "textract",
                    aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
                    aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
                    region_name=self.AWS_REGION
                )
                self.logger.info("Textract client initialized")
            return True
        except Exception as e:
            self.logger.error(f"Textract initialization failed: {str(e)}")
            return False

    def _initialize_doctr(self) -> bool:
        """Initialize DocTR predictor for fallback OCR"""
        if not DOCTR_AVAILABLE:
            self.logger.warning("DocTR not available - cannot initialize fallback OCR")
            return False
            
        try:
            if self.doctr_predictor is None:
                self.logger.info("Initializing DocTR predictor...")
                self.doctr_predictor = ocr_predictor(
                    det_arch="db_mobilenet_v3_large",
                    reco_arch="crnn_vgg16_bn",
                    pretrained=True,
                    assume_straight_pages=True,
                    detect_language=False,
                )
                self.logger.info("DocTR predictor initialized")
            return True
        except Exception as e:
            self.logger.error(f"DocTR initialization failed: {str(e)}")
            return False

    def _encode_png(self, np_img: np.ndarray) -> bytes:
        """Encode a numpy RGB uint8 image to PNG bytes."""
        img = Image.fromarray(np_img)
        buf = BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    def _ensure_rgb_uint8(self, img: np.ndarray) -> np.ndarray:
        """Ensure np array is RGB uint8."""
        if img.dtype != np.uint8:
            img = img.astype(np.uint8, copy=False)
        if img.ndim == 2:
            img = np.stack([img] * 3, axis=-1)
        elif img.ndim == 3 and img.shape[2] == 4:
            img = img[:, :, :3]
        return img

    def _load_and_preprocess(self, path: str) -> np.ndarray:
        """Load image, convert to RGB, upscale & autocontrast (helps small labels)."""
        pil = Image.open(path).convert("RGB")
        if pil.width < 1500:
            pil = pil.resize((pil.width * 2, pil.height * 2))
        pil = ImageOps.autocontrast(pil)
        return np.asarray(pil, dtype=np.uint8)

    def extract_text_with_doctr(self, image_path: str) -> Dict[str, Any]:
        """Extract text using DocTR OCR as fallback"""
        if not DOCTR_AVAILABLE:
            return {"success": False, "text_lines": [], "error": "DocTR not available"}
        
        try:
            self.logger.info("Starting DocTR OCR fallback")
            start_time = time.time()
            
            if not self._initialize_doctr():
                return {"success": False, "text_lines": [], "error": "Failed to initialize DocTR"}
            
            rgb = self._ensure_rgb_uint8(self._load_and_preprocess(image_path))
            
            try:
                doc = DocumentFile.from_images([rgb])
            except Exception:
                png_bytes = self._encode_png(rgb)
                doc = DocumentFile.from_images([png_bytes])
            
            result = self.doctr_predictor(doc)
            text_lines = []
            line_counter = 0
            
            for page in result.pages:
                for block in page.blocks:
                    for line in block.lines:
                        words = [w.value.strip() for w in line.words if w.value]
                        words = [w for w in words if not (len(w) == 1 and w.isalpha() and w.islower())]
                        
                        if words:
                            line_text = " ".join(words)
                            
                            if line.words:
                                avg_left = np.mean([w.geometry[0][0] for w in line.words])
                                avg_top = np.mean([w.geometry[0][1] for w in line.words])
                                avg_right = np.mean([w.geometry[1][0] for w in line.words])
                                avg_bottom = np.mean([w.geometry[1][1] for w in line.words])
                                
                                bbox = {
                                    "Left": float(avg_left),
                                    "Top": float(avg_top),
                                    "Width": float(avg_right - avg_left),
                                    "Height": float(avg_bottom - avg_top)
                                }
                                
                                text_lines.append({
                                    "text": line_text,
                                    "bbox": bbox,
                                    "confidence": 85.0,
                                    "used": False
                                })
                                line_counter += 1
            
            processing_time = time.time() - start_time
            self.logger.info(f"DocTR OCR completed in {processing_time:.3f}s - extracted {len(text_lines)} lines")
            
            return {
                "success": True,
                "text_lines": text_lines,
                "processing_time": processing_time,
                "method": "doctr"
            }
            
        except Exception as e:
            self.logger.error(f"DocTR OCR failed: {str(e)}")
            return {"success": False, "text_lines": [], "error": str(e)}

    def extract_text_with_textract(self, image_path: str) -> Dict[str, Any]:
        """Extract text using AWS Textract"""
        try:
            if not self._initialize_textract():
                return {"success": False, "text_lines": [], "error": "Failed to initialize Textract"}
            
            self.logger.info("Extracting text with AWS Textract...")
            start_time = time.time()
            
            with open(image_path, "rb") as img_file:
                response = self.textract_client.detect_document_text(
                    Document={"Bytes": img_file.read()}
                )
            
            text_lines = self.extract_all_text_lines(response)
            processing_time = time.time() - start_time
            
            self.logger.info(f"Textract completed in {processing_time:.3f}s - extracted {len(text_lines)} lines")
            
            return {
                "success": True,
                "text_lines": text_lines,
                "processing_time": processing_time,
                "method": "textract"
            }
            
        except (ClientError, NoCredentialsError) as e:
            self.logger.error(f"AWS Textract failed: {str(e)}")
            return {"success": False, "text_lines": [], "error": f"AWS Error: {str(e)}"}
        except Exception as e:
            self.logger.error(f"Textract error: {str(e)}")
            return {"success": False, "text_lines": [], "error": str(e)}

    def extract_text_with_fallback(self, image_path: str) -> Dict[str, Any]:

        textract_result = self.extract_text_with_textract(image_path)
        
        if textract_result["success"] and len(textract_result["text_lines"]) > 0:
            return textract_result
        
        if self.USE_DOCTR_FALLBACK:
            self.logger.warning("Textract failed or returned no text, falling back to DocTR")
            doctr_result = self.extract_text_with_doctr(image_path)
            
            if doctr_result["success"]:
                return doctr_result
        
        return textract_result

    def pixel_to_norm(self, x1: float, y1: float, x2: float, y2: float, W: int, H: int) -> Dict[str, float]:
        return {"Left": float(x1/W), "Top": float(y1/H), "Width": float((x2-x1)/W), "Height": float((y2-y1)/H)}

    def detect_columns_smart(self, sections: List[Dict]) -> List[List[Dict]]:
        if not sections:
            return []
        
        sections_sorted = sorted(sections, key=lambda s: s["bbox_norm"]["Left"])
        columns = []
        current_column = [sections_sorted[0]]
        
        for i in range(1, len(sections_sorted)):
            prev_section = sections_sorted[i-1]
            curr_section = sections_sorted[i]
            
            prev_right = prev_section["bbox_norm"]["Left"] + prev_section["bbox_norm"]["Width"]
            curr_left = curr_section["bbox_norm"]["Left"]
            gap = curr_left - prev_right
            
            if gap > self.COLUMN_GAP_THRESHOLD:
                columns.append(current_column)
                current_column = [curr_section]
            else:
                current_column.append(curr_section)
        
        columns.append(current_column)
        
        for column in columns:
            column.sort(key=lambda s: s["bbox_norm"]["Top"])
        
        return columns

    def extract_all_text_lines(self, textract_response: Dict) -> List[Dict]:
        text_lines = []
        
        for block in textract_response.get("Blocks", []):
            if block.get("BlockType") != "LINE":
                continue
            if block.get("Confidence", 0) < self.CONFIDENCE_MIN:
                continue
            
            text = (block.get("Text") or "").strip()
            if not text:
                continue
                
            bbox = block["Geometry"]["BoundingBox"]
            text_lines.append({
                "text": text,
                "bbox": bbox,
                "confidence": float(block.get("Confidence", 0)),
                "used": False
            })
        
        return text_lines

    def assign_text_to_sections(self, sections: List[Dict], text_lines: List[Dict]):
        for section in sections:
            section["assigned_text"] = []
            bbox = section["bbox_norm"]
            
            search_area = {
                "Left": max(0, bbox["Left"] - 0.01),
                "Top": max(0, bbox["Top"] - 0.01), 
                "Width": min(1, bbox["Width"] + 0.02),
                "Height": min(1, bbox["Height"] + 0.02)
            }
            search_area["Right"] = search_area["Left"] + search_area["Width"]
            search_area["Bottom"] = search_area["Top"] + search_area["Height"]
            
            candidates = []
            for line in text_lines:
                if line["used"]:
                    continue
                    
                line_center_x = line["bbox"]["Left"] + line["bbox"]["Width"] / 2
                line_center_y = line["bbox"]["Top"] + line["bbox"]["Height"] / 2
                
                if (search_area["Left"] <= line_center_x <= search_area["Right"] and
                    search_area["Top"] <= line_center_y <= search_area["Bottom"]):
                    candidates.append(line)
            
            candidates.sort(key=lambda x: (round(x["bbox"]["Top"], 3), x["bbox"]["Left"]))
            
            for candidate in candidates:
                section["assigned_text"].append(candidate["text"])
                candidate["used"] = True

    def process_sections_by_column(self, columns: List[List[Dict]], text_lines: List[Dict]) -> List[Dict]:
        all_sections = [section for column in columns for section in column]
        self.assign_text_to_sections(all_sections, text_lines)
        
        final_sections = []
        
        for col_idx, column in enumerate(columns):
            current_section = None
            section_counter = 0
            
            for section in column:
                section_type = section["class_name"]
                assigned_text = section.get("assigned_text", [])
                
                if not assigned_text and section_type not in ["figure", "table"]:
                    continue
                
                if section_type == "title":
                    if current_section and current_section["content"]:
                        final_sections.append(current_section)
                    
                    current_section = {
                        "id": f"col{col_idx+1}_sec{section_counter+1}",
                        "column": col_idx + 1,
                        "type": "menu_section",
                        "title": " ".join(assigned_text) if assigned_text else "Section",
                        "content": [],
                        "bbox": section["bbox_norm"],
                        "confidence": float(section.get("confidence", 0))
                    }
                    section_counter += 1
                    
                elif section_type in ["plain_text", "figure"]:
                    if not current_section:
                        current_section = {
                            "id": f"col{col_idx+1}_sec{section_counter+1}",
                            "column": col_idx + 1,
                            "type": "menu_section", 
                            "title": "Menu Items",
                            "content": [],
                            "bbox": section["bbox_norm"],
                            "confidence": float(section.get("confidence", 0))
                        }
                        section_counter += 1
                    
                    if assigned_text:
                        current_section["content"].extend(assigned_text)
                        current_section["bbox"] = self.merge_bboxes(
                            current_section["bbox"], section["bbox_norm"]
                        )
                
                elif section_type == "table" and assigned_text:
                    final_sections.append({
                        "id": f"col{col_idx+1}_table{section_counter+1}",
                        "column": col_idx + 1,
                        "type": "table",
                        "title": "Menu Table",
                        "content": assigned_text,
                        "bbox": section["bbox_norm"],
                        "confidence": float(section.get("confidence", 0))
                    })
                    section_counter += 1
            
            if current_section and current_section["content"]:
                final_sections.append(current_section)
        
        return final_sections

    def merge_bboxes(self, bbox1: Dict, bbox2: Dict) -> Dict:
        left = min(bbox1["Left"], bbox2["Left"])
        top = min(bbox1["Top"], bbox2["Top"])
        right = max(bbox1["Left"] + bbox1["Width"], bbox2["Left"] + bbox2["Width"])
        bottom = max(bbox1["Top"] + bbox1["Height"], bbox2["Top"] + bbox2["Height"])
        
        return {
            "Left": float(left),
            "Top": float(top),
            "Width": float(right - left),
            "Height": float(bottom - top)
        }

    def is_price_line(self, text: str) -> bool:
        if not text or len(text.strip()) == 0:
            return False
            
        text_clean = text.strip()
        
        if len(text_clean) > 25:
            return False
        
        if any(char in text_clean for char in ['₹', '$', '£', '€']):
            if any(char.isdigit() for char in text_clean):
                return True
        
        for pattern in self.compiled_price_patterns:
            if pattern.match(text_clean):
                return True
        
        if text_clean.isdigit():
            num = int(text_clean)
            if 1 <= num <= 9999:
                return True
        
        return False

    def clean_and_format_content(self, content_lines: List[str]) -> List[str]:
        if not content_lines:
            return []
        
        cleaned = []
        for line in content_lines:
            line = line.strip()
            
            if not line or len(line) <= 1:
                continue
            
            if self.is_price_line(line):
                continue
            
            cleaned_line = re.sub(r'^[0-9]+\.?\s*', '', line)
            cleaned_line = cleaned_line.strip()
            
            if len(cleaned_line) <= 1:
                continue
            
            cleaned.append(cleaned_line)
        
        return cleaned

    def convert_to_json_serializable(self, obj):
        """Convert numpy types to Python native types for JSON serialization"""
        if isinstance(obj, dict):
            return {key: self.convert_to_json_serializable(value) for key, value in obj.items()}
        elif isinstance(obj, list):
            return [self.convert_to_json_serializable(item) for item in obj]
        elif isinstance(obj, (np.integer, np.floating, np.ndarray)):
            return obj.item() if hasattr(obj, 'item') else float(obj)
        elif isinstance(obj, np.bool_):
            return bool(obj)
        elif hasattr(obj, 'cpu'):  # PyTorch tensor
            return float(obj.cpu().numpy())
        else:
            return obj

    @torch.inference_mode()
    def extract_menu(self, image_path: str) -> Dict[str, Any]:
        """
        Extract menu from image - image_path is now REQUIRED parameter
        """
        if not image_path:
            raise ValueError("image_path is required for production use")
        
        start_time = time.time()
        
        result = {
            "success": False,
            "sections": [],
            "metadata": {
                "processing_time": 0,
                "model_detection_time": 0,
                "ocr_time": 0,
                "ocr_method": None,
                "image_path": image_path,
                "columns_detected": 0,
                "total_items": 0,
                "device_used": str(self.DEVICE),
                "doctr_available": DOCTR_AVAILABLE,
                "fallback_used": False
            },
            "error": None
        }
        
        try:
            if not os.path.exists(image_path):
                raise FileNotFoundError(f"Image not found: {image_path}")
            
            if not self._initialize_model():
                raise RuntimeError("Failed to initialize YOLO model")
            
            W, H = Image.open(image_path).size
            self.logger.info(f"Processing image: {image_path} ({W}x{H})")
            
            self.logger.info("Detecting document layout...")
            detection_start = time.time()
            
            if torch.cuda.is_available():
                with torch.amp.autocast('cuda'):
                    results = self.model.predict(
                        image_path, 
                        imgsz=self.YOLO_IMGSZ, 
                        conf=self.YOLO_CONF, 
                        device=self.DEVICE,
                        verbose=False
                    )[0]
            else:
                results = self.model.predict(
                    image_path, 
                    imgsz=self.YOLO_IMGSZ, 
                    conf=self.YOLO_CONF, 
                    device=self.DEVICE,
                    verbose=False
                )[0]
            
            detection_time = time.time() - detection_start
            result["metadata"]["model_detection_time"] = float(detection_time)
            self.logger.info(f"Layout detection completed in {detection_time:.3f}s")
            
            if results.boxes is None or len(results.boxes) == 0:
                result["error"] = "No layout sections detected"
                result["metadata"]["processing_time"] = float(time.time() - start_time)
                return self.convert_to_json_serializable(result)
            
            sections = []
            for i, box in enumerate(results.boxes):
                x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                class_id = int(box.cls[0].cpu().numpy())
                confidence = float(box.conf[0].cpu().numpy())
                
                sections.append({
                    "index": i,
                    "class_id": class_id,
                    "class_name": self.CLASS_MAP.get(class_id, f"class_{class_id}"),
                    "confidence": confidence,
                    "bbox_norm": self.pixel_to_norm(float(x1), float(y1), float(x2), float(y2), W, H)
                })
            
            columns = self.detect_columns_smart(sections)
            self.logger.info(f"Detected {len(columns)} columns with {len(sections)} sections")
            
            ocr_result = self.extract_text_with_fallback(image_path)
            
            if not ocr_result["success"]:
                raise RuntimeError(f"Both OCR methods failed: {ocr_result['error']}")
            
            text_lines = ocr_result["text_lines"]
            ocr_time = ocr_result["processing_time"]
            ocr_method = ocr_result["method"]
            
            result["metadata"]["ocr_time"] = float(ocr_time)
            result["metadata"]["ocr_method"] = ocr_method
            result["metadata"]["fallback_used"] = ocr_method == "doctr"
            
            self.logger.info(f"Text extraction completed using {ocr_method.upper()} in {ocr_time:.3f}s")
            
            final_sections = self.process_sections_by_column(columns, text_lines)
            
            for section in final_sections:
                if section["type"] in ["menu_section", "table"]:
                    section["content"] = self.clean_and_format_content(section["content"])
            
            total_items = sum(len(section["content"]) for section in final_sections)
            processing_time = time.time() - start_time
            
            result.update({
                "success": True,
                "sections": final_sections,
                "metadata": {
                    "processing_time": float(processing_time),
                    "model_detection_time": float(detection_time),
                    "ocr_time": float(ocr_time),
                    "ocr_method": ocr_method,
                    "image_path": image_path,
                    "image_dimensions": {"width": int(W), "height": int(H)},
                    "columns_detected": len(columns),
                    "total_sections": len(final_sections),
                    "total_items": total_items,
                    "device_used": str(self.DEVICE),
                    "doctr_available": DOCTR_AVAILABLE,
                    "fallback_used": ocr_method == "doctr",
                    "text_lines_extracted": len(text_lines)
                }
            })
            
            self.logger.info(f"Complete extraction finished in {processing_time:.3f}s")
            
        except Exception as e:
            error_msg = f"Extraction failed: {str(e)}"
            self.logger.error(error_msg)
            self.logger.error(traceback.format_exc())
            result["error"] = error_msg
            result["metadata"]["processing_time"] = float(time.time() - start_time)
        
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        
        return self.convert_to_json_serializable(result)

    def print_results(self, result: Dict[str, Any]):
        if not result["success"]:
            print(f"Extraction failed: {result['error']}")
            return
        
        print("\n MENU EXTRACTION RESULTS")
        print("=" * 50)
        
        for section in result["sections"]:
            print(f"\n[{section['id']}] {section['title'].upper()}")
            print("-" * 40)
            
            if section["type"] in ["menu_section", "table"]:
                if section["content"]:
                    for i, item in enumerate(section["content"], 1):
                        print(f"  {i:2d}. {item}")
                else:
                    print("  (No items found)")