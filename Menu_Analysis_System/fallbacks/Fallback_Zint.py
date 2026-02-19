from __future__ import annotations
import re, logging
from typing import Dict, Any, List, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
from configs.config import Settings

settings = Settings()
DEFAULT_MODEL = settings.INTELLIGENCE_SYSTEM_ZEROSHORT_MODEL
DEVICE = settings.DEVICE

log = logging.getLogger("zero-shot-enricher")
if not log.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("%(asctime)s - %(levelname)s - %(message)s"))
    log.addHandler(h)
log.setLevel(logging.INFO)

def _compact(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip())

def _safe_get_string(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()

class BatchedZeroShotTransformer:

    def __init__(self, batch_size: int = 32):
        self.zero_shot_pipeline = None
        self.batch_size = batch_size
        self._lock = threading.Lock()
        self._initialize_zero_shot()

    def _initialize_zero_shot(self):
        try:
            from transformers import pipeline
            log.info("Loading facebook/bart-large-mnli for BATCHED zero-shot classification...")

            self.zero_shot_pipeline = pipeline(
                "zero-shot-classification",
                model=DEFAULT_MODEL,
                device=DEVICE,  
                batch_size=self.batch_size
            )
            log.info(f"Batched zero-shot transformer ready (batch_size={self.batch_size})")
        except Exception as e:
            log.error(f"Failed to load zero-shot model: {e}")
            self.zero_shot_pipeline = None

    def _build_context_text(self, dish: str, description: str = "", restaurant_type: str = "") -> str:
        parts = []
        
        if dish:
            parts.append(dish)
        
        if description:
            parts.append(description)
        
        if restaurant_type:
            restaurant_type = restaurant_type.replace("_", " ").replace("restaurant", "").strip()
            if restaurant_type:
                parts.append(f"from {restaurant_type} restaurant")
        
        return ". ".join(parts)

    def batch_classify_cooking_methods(self, dishes_data: List[Dict[str, str]], restaurant_type: str = "") -> List[str]:
        if not self.zero_shot_pipeline:
            log.warning("Zero-shot pipeline not available, returning defaults")
            return ["sautéed"] * len(dishes_data)

        if not dishes_data:
            return []

        try:
            texts = []
            for data in dishes_data:
                dish = _safe_get_string(data.get("dish", ""))
                description = _safe_get_string(data.get("description", ""))
                
                if dish:
                    context = self._build_context_text(dish, description, restaurant_type)
                    texts.append(context)
                else:
                    texts.append("unknown dish")
            
            candidate_labels = [
                "grilled", "fried", "baked", "steamed", "boiled", 
                "sautéed", "roasted", "braised", "stir-fried", 
                "deep-fried", "pan-fried", "smoked", "raw", "poached",
                "tandoori", "barbecued", "wok-tossed", "pressure-cooked"
            ]

            log.info(f"Batch classifying cooking methods for {len(texts)} dishes...")
            
            with self._lock:
                results = self.zero_shot_pipeline(
                    texts,
                    candidate_labels=candidate_labels,
                    multi_label=False
                )
            
            methods = []
            for i, result in enumerate(results):
                method = result["labels"][0].lower()
                confidence = result["scores"][0]
                dish_name = dishes_data[i].get("dish", f"item_{i}")
                
                log.debug(f"Cooking method for '{dish_name}': {method} (confidence: {confidence:.2f})")
                methods.append(method)
            
            log.info(f"Batch cooking method classification completed: {len(methods)} results")
            return methods
            
        except Exception as e:
            log.error(f"Batch cooking method classification failed: {e}")
            return ["sautéed"] * len(dishes_data)

    def batch_classify_cuisine_types(self, dishes_data: List[Dict[str, str]], restaurant_type: str = "") -> List[str]:
        """Batch classify cuisine types for multiple dishes at once - MUCH FASTER!"""
        if not self.zero_shot_pipeline:
            log.warning("Zero-shot pipeline not available, returning defaults")
            return [self._get_default_cuisine(restaurant_type)] * len(dishes_data)

        if not dishes_data:
            return []

        try:
            texts = []
            for data in dishes_data:
                dish = _safe_get_string(data.get("dish", ""))
                description = _safe_get_string(data.get("description", ""))
                
                if dish:
                    context = self._build_context_text(dish, description, restaurant_type)
                    texts.append(context)
                else:
                    texts.append("unknown dish")
            
            candidate_labels = [
                "Italian", "Chinese", "Japanese", "Indian", "Thai",
                "Mexican", "French", "Mediterranean", "American", 
                "Korean", "Vietnamese", "Spanish", "Greek", "Turkish",
                "Middle Eastern", "International"
            ]

            log.info(f"Batch classifying cuisine types for {len(texts)} dishes...")
            
            with self._lock:
                results = self.zero_shot_pipeline(
                    texts,
                    candidate_labels=candidate_labels,
                    multi_label=False
                )
            
            cuisines = []
            for i, result in enumerate(results):
                cuisine = result["labels"][0]
                confidence = result["scores"][0]
                dish_name = dishes_data[i].get("dish", f"item_{i}")
                
                log.debug(f"Cuisine type for '{dish_name}': {cuisine} (confidence: {confidence:.2f})")
                cuisines.append(cuisine)
            
            log.info(f"Batch cuisine type classification completed: {len(cuisines)} results")
            return cuisines
            
        except Exception as e:
            log.error(f"Batch cuisine type classification failed: {e}")
            return [self._get_default_cuisine(restaurant_type)] * len(dishes_data)

    def _get_default_cuisine(self, restaurant_type: str) -> str:
        """Get default cuisine based on restaurant type"""
        restaurant_type = restaurant_type.lower()
        
        cuisine_map = {
            "italian": "Italian",
            "chinese": "Chinese", 
            "japanese": "Japanese",
            "indian": "Indian",
            "thai": "Thai",
            "mexican": "Mexican",
            "french": "French",
            "korean": "Korean",
            "vietnamese": "Vietnamese",
            "mediterranean": "Mediterranean",
            "american": "American",
            "spanish": "Spanish",
            "greek": "Greek",
            "turkish": "Turkish"
        }
        
        for key, cuisine in cuisine_map.items():
            if key in restaurant_type:
                return cuisine
        
        return "International"

def _process_section_batch(section_data: Tuple[Dict[str, Any], str, BatchedZeroShotTransformer]) -> Dict[str, Any]:
    """Process a section using batched classification - for parallel processing"""
    section, restaurant_type, transformer = section_data
    
    if not isinstance(section, dict):
        return {"title": "Invalid Section", "items": []}
    
    section_title = section.get("title", "Unknown Section")
    items = section.get("items", [])
    
    if not items:
        return {"title": section_title, "items": []}
    
    log.info(f"Processing section '{section_title}' with {len(items)} items...")
    
    dishes_data = []
    valid_items = []
    
    for item in items:
        if isinstance(item, dict):
            dish_name = _safe_get_string(item.get("name", "") or item.get("dish", ""))
            description = _safe_get_string(item.get("description"))
            
            dishes_data.append({
                "dish": dish_name,
                "description": description
            })
            valid_items.append(item)
    
    if not dishes_data:
        return {"title": section_title, "items": []}
    
    cooking_methods = transformer.batch_classify_cooking_methods(dishes_data, restaurant_type)
    cuisine_types = transformer.batch_classify_cuisine_types(dishes_data, restaurant_type)
    
    enriched_items = []
    for i, item in enumerate(valid_items):
        enriched_item = item.copy()
        enriched_item["cookingmethod"] = cooking_methods[i] if i < len(cooking_methods) else "sautéed"
        enriched_item["cuisinetype"] = cuisine_types[i] if i < len(cuisine_types) else transformer._get_default_cuisine(restaurant_type)
        enriched_items.append(enriched_item)
    
    log.info(f"Completed section '{section_title}' - processed {len(enriched_items)} items")
    return {"title": section_title, "items": enriched_items}

class FallbackEnricher:

    
    def __init__(self, batch_size: int = 32, max_workers: int = 2):
        self.transformer = None
        self.batch_size = batch_size
        self.max_workers = max_workers
        
    def _lazy_load_transformer(self):
        """Load transformer only when needed to avoid startup delays"""
        if self.transformer is None:
            log.info(f"Loading batched zero-shot transformer (batch_size={self.batch_size})...")
            self.transformer = BatchedZeroShotTransformer(batch_size=self.batch_size)
            if not self.transformer.zero_shot_pipeline:
                raise RuntimeError("Failed to load batched zero-shot transformer")
            log.info("Batched zero-shot transformer loaded successfully")
    
    def enrich_menu_data(self, slim: Dict[str, Any]) -> Dict[str, Any]:
        log.info("Starting BATCHED zero-shot fallback enrichment...")
        
        if not isinstance(slim, dict) or "sections" not in slim:
            log.error(f"Invalid input data: {type(slim)}")
            raise ValueError("Input must be the slim JSON from parse-menu-llm")
        
        self._lazy_load_transformer()
        
        restaurant_type = slim.get("restaurant_type", "")
        sections = slim.get("sections", [])
        
        log.info(f"Restaurant type: '{restaurant_type}'")
        log.info(f"Processing {len(sections)} sections with BATCHED classification...")
        
        total_items = sum(len(section.get("items", [])) for section in sections if isinstance(section, dict))
        log.info(f"Total items to process: {total_items}")
        
        if len(sections) > 1 and self.max_workers > 1:
            log.info(f"Using parallel processing with {self.max_workers} workers...")
            
            section_data = [(section, restaurant_type, self.transformer) for section in sections]
            
            enriched_sections = []
            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                future_to_section = {
                    executor.submit(_process_section_batch, data): i 
                    for i, data in enumerate(section_data)
                }
                
                results = [None] * len(sections)
                for future in as_completed(future_to_section):
                    section_idx = future_to_section[future]
                    try:
                        result = future.result()
                        results[section_idx] = result
                    except Exception as e:
                        log.error(f"Section {section_idx} processing failed: {e}")
                        results[section_idx] = {"title": "Error Section", "items": []}
                
                enriched_sections = [r for r in results if r is not None]
        else:
            log.info("Using single-threaded batched processing...")
            enriched_sections = []
            for section in sections:
                result = _process_section_batch((section, restaurant_type, self.transformer))
                enriched_sections.append(result)
        
        processed_items = sum(len(section["items"]) for section in enriched_sections)
        
        log.info(f"🚀 BATCHED zero-shot enrichment completed: {processed_items}/{total_items} items processed")        
        return {"sections": enriched_sections}

def enrich_menu_with_zero_shot(slim: Dict[str, Any]) -> Dict[str, Any]:
    enricher = FallbackEnricher(batch_size=32, max_workers=2)
    return enricher.enrich_menu_data(slim)