from transformers import CLIPProcessor, CLIPModel
from PIL import Image
import torch
import numpy as np
from typing import List, Tuple, Dict
import logging
from dishes import global_food_database
from concurrent.futures import ThreadPoolExecutor, as_completed
import math
import gc

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class GlobalFoodRecognizer:
    """
    Ultra-comprehensive global food recognition system using CLIP
    Covers 1000+ food items from all cuisines worldwide
    """
    
    def __init__(self):
        self.processor = None
        self.model = None
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.dtype = torch.float16 if torch.cuda.is_available() else torch.float32
        self.batch_size = 256              # dishes per batch
        self.prompts_per_food = 1          # keep 1 for speed; set 2 if needed
        self.num_workers = min(8, max(2, torch.get_num_threads() // 2))
        self.load_model()
        
        # MASSIVE GLOBAL FOOD DATABASE - works up to 20k with batching
        self.global_food_database = global_food_database
    
    def load_model(self):
        """Load CLIP model optimized for food recognition"""
        try:
            logger.info("Loading CLIP model for global food recognition...")
            self.processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
            self.model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32")
            self.model.to(self.device)
            if self.dtype == torch.float16:
                self.model.half()
            self.model.eval()
            logger.info("CLIP model loaded successfully!")
        except Exception as e:
            logger.error(f"Failed to load CLIP model: {e}")
            raise e

    def _make_templates(self) -> List[str]:
        if self.prompts_per_food <= 1:
            return ["a photo of {}"]
        # keep only two lightweight templates if needed
        return ["a photo of {}", "a dish of {}"]

    def _build_prompts_for_batch(self, foods_batch: List[str], templates: List[str]) -> List[str]:
        if len(templates) == 1:
            t = templates[0]
            return [t.format(f) for f in foods_batch]
        prompts = []
        for f in foods_batch:
            for t in templates:
                prompts.append(t.format(f))
        return prompts

    def predict_food(self, image: Image.Image, top_k: int = 10) -> List[Tuple[str, float]]:
        """
        Batched prediction over large label sets (e.g., 20k dishes).
        """
        if not self.model or not self.processor:
            raise ValueError("Model not loaded properly")
        try:
            if image.mode != 'RGB':
                image = image.convert('RGB')

            with torch.inference_mode():
                img_inputs = self.processor(images=image, return_tensors="pt")
                img_inputs = {k: v.to(self.device) for k, v in img_inputs.items()}
                if self.dtype == torch.float16:
                    img_inputs["pixel_values"] = img_inputs["pixel_values"].half()
                img_feat = self.model.get_image_features(**img_inputs)
                img_feat = img_feat / img_feat.norm(dim=-1, keepdim=True)
                if self.dtype == torch.float32:
                    img_feat = img_feat.float()

            templates = self._make_templates()
            prompts_per_food = len(templates)
            food_scores: Dict[str, float] = {}
            n = len(self.global_food_database)
            total_batches = math.ceil(n / self.batch_size)

            # parallel prompt building to overlap CPU work
            def build_batch_prompts(start_idx: int):
                end_idx = min(start_idx + self.batch_size, n)
                foods_batch = self.global_food_database[start_idx:end_idx]
                prompts = self._build_prompts_for_batch(foods_batch, templates)
                return start_idx, foods_batch, prompts

            futures = []
            with ThreadPoolExecutor(max_workers=self.num_workers) as pool:
                for start in range(0, n, self.batch_size):
                    futures.append(pool.submit(build_batch_prompts, start))

                for fut in as_completed(futures):
                    start_idx, foods_batch, prompts = fut.result()

                    with torch.inference_mode():
                        inputs = self.processor(
                            text=prompts,
                            images=image,
                            return_tensors="pt",
                            padding=True,
                            truncation=True
                        )
                        inputs = {k: v.to(self.device) for k, v in inputs.items()}
                        if self.dtype == torch.float16:
                            if "pixel_values" in inputs:
                                inputs["pixel_values"] = inputs["pixel_values"].half()

                        outputs = self.model(**inputs)
                        logits_per_image = outputs.logits_per_image  # [1, B*P]
                        probs = logits_per_image.softmax(dim=-1).squeeze(0).detach()

                        if prompts_per_food == 1:
                            for j, food in enumerate(foods_batch):
                                score = float(probs[j])
                                prev = food_scores.get(food)
                                if prev is None or score > prev:
                                    food_scores[food] = score
                        else:
                            for j, food in enumerate(foods_batch):
                                s = j * prompts_per_food
                                e = s + prompts_per_food
                                score = float(torch.max(probs[s:e]))
                                prev = food_scores.get(food)
                                if prev is None or score > prev:
                                    food_scores[food] = score

                        del inputs, outputs, logits_per_image, probs
                        if torch.cuda.is_available():
                            torch.cuda.empty_cache()
                        gc.collect()

            if not food_scores:
                return []

            sorted_foods = sorted(food_scores.items(), key=lambda x: x[1], reverse=True)
            return sorted_foods[:top_k]

        except Exception as e:
            logger.error(f"Error in food prediction: {e}")
            return []
    
    def get_best_prediction(self, image: Image.Image) -> Tuple[str, float]:
        """
        Get the single best prediction for a food image
        Returns: (food_name, confidence_score)
        """
        predictions = self.predict_food(image, top_k=1)
        if predictions:
            return predictions[0]
        return ("Unknown food item", 0.0)
    
    def analyze_food_image(self, image: Image.Image) -> Dict:
        """
        Comprehensive food analysis returning detailed results
        """
        try:
            predictions = self.predict_food(image, top_k=10)
            best_prediction = predictions[0] if predictions else ("Unknown", 0.0)
            
            return {
                'best_prediction': best_prediction[0],
                'confidence': best_prediction[1],
                'top_predictions': predictions,
                'total_categories': len(self.global_food_database),
                'status': 'success'
            }
        except Exception as e:
            return {
                'best_prediction': 'Error',
                'confidence': 0.0,
                'top_predictions': [],
                'total_categories': len(self.global_food_database),
                'status': 'error',
                'error_message': str(e)
            }

def create_global_food_recognizer():
    """Factory function to create the global food recognizer"""
    return GlobalFoodRecognizer()