import os
import json
import time
import logging
from typing import Dict, Any, List, Optional, Union
from groq import Groq
from configs.config import Settings
from fallbacks.Zeroshort import add_oil_analysis_to_menu
from utils.groq_rate_limiter import groq_api_call


settings = Settings()
DEFAULT_MODEL = settings.OIL_INFERENCE_MODEL
REQ_TIMEOUT_S = settings.OIL_INFERENCE_REQ_TIMEOUT_S
MAX_RETRIES = settings.OIL_INFERENCE_MAX_RETRIES

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class LLMOilInferenceEngine:
    def __init__(self):
        self.logger = logging.getLogger("llm_oil_inference")
        self.model = DEFAULT_MODEL
        self.timeout = REQ_TIMEOUT_S
        self.max_retries = MAX_RETRIES
        
    def _get_client(self) -> Groq:
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise RuntimeError("GROQ_API_KEY not set")
        return Groq(api_key=api_key)

    def _create_oil_analysis_prompt(self, processed_menu: Dict[str, Any]) -> str:
        dishes = []
        for section in processed_menu.get("sections", []):
            for item in section.get("items", []):
                dishes.append({
                    "dish": item.get("dish"),
                    "cooking_method": item.get("cookingmethod"),
                    "cuisine_type": item.get("cuisinetype"),
                    "section": section.get("title")
                })
        
        prompt = f"""You are a world-renowned culinary expert and food scientist with comprehensive knowledge of cooking oils used in authentic cuisines worldwide.

Use your vast culinary database to predict the MOST ACCURATE cooking oils for each dish. Consider ALL parameters:

1. DISH NAME: Traditional preparation and ingredients
2. COOKING METHOD: Oil requirements for the specific technique  
3. CUISINE TYPE: Authentic regional oil preferences and cultural traditions
4. CULINARY CONTEXT: Restaurant type and authentic preparation methods

CRITICAL: Return probabilities as NUMBERS (0.6, 0.3, 0.1) that sum to 1.0

GUIDELINES:
- Oil-free items (fresh juices, ice cream, raw salads) → "no_oil_required": 1.0
- Indian cuisine → ghee, mustard oil, coconut oil, sunflower oil
- Chinese cuisine → peanut oil, sesame oil, soybean oil
- Italian cuisine → olive oil, sunflower oil
- Deep-frying → peanut oil, sunflower oil, canola oil
- Grilling/tandoori → ghee, butter, olive oil

OUTPUT FORMAT (probabilities must be NUMBERS):
{{
  "predictions": [
    {{
      "dish": "dish_name",
      "oils": {{
        "primary_oil": 0.6,
        "secondary_oil": 0.25,
        "tertiary_oil": 0.15
      }}
    }}
  ]
}}

DISHES: {json.dumps(dishes, separators=(',', ':'))}"""
        
        return prompt

    def _fallback_to_zero_shot(self, processed_menu: Dict[str, Any]) -> Dict[str, Any]:
        try:
           return add_oil_analysis_to_menu(processed_menu)
        except Exception as e:
            self.logger.error(f"Zero-shot fallback failed: {e}")
            raise RuntimeError(f"Both LLM and zero-shot failed: {e}")
        
    @groq_api_call
    def analyze_menu_oils(self, processed_menu: Dict[str, Any]) -> Dict[str, Any]:
        if not processed_menu.get("sections"):
            raise ValueError("No menu sections found for oil analysis")
        
        self.logger.info("Starting intelligent LLM-based oil inference analysis...")
        
        prompt = self._create_oil_analysis_prompt(processed_menu)
        
        messages = [
            {
                "role": "system",
                "content": "You are a culinary expert. Predict accurate cooking oils. CRITICAL: Return probabilities as numbers (0.6, 0.3, 0.1) not strings. Return only valid JSON."
            },
            {
                "role": "user", 
                "content": prompt
            }
        ]
        
        client = self._get_client()
        
        for attempt in range(1, self.max_retries + 1):
            try:
                self.logger.info(f"Making intelligent LLM call for oil analysis (attempt {attempt})")
                start_time = time.time()
                
                response = client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=0.4,
                    max_tokens=3500,
                    timeout=self.timeout,
                    response_format={"type": "json_object"}
                )
                
                processing_time = time.time() - start_time
                self.logger.info(f"LLM oil analysis completed in {processing_time:.2f}s")
                
                response_text = response.choices[0].message.content
                if not response_text:
                    raise ValueError("Empty response from LLM")
                
                oil_analysis = self._parse_response(response_text)
                formatted_result = self._add_oils_to_menu(oil_analysis, processed_menu)
                
                dishes_count = len(oil_analysis.get('predictions', []))
                self.logger.info(f"Successfully analyzed {dishes_count} dishes with intelligent oil predictions")
                return formatted_result
                
            except Exception as e:
                if attempt < self.max_retries:
                    wait_time = 2 ** attempt
                    self.logger.warning(f"Oil analysis attempt {attempt} failed: {e}. Retrying in {wait_time}s...")
                    time.sleep(wait_time)
                else:
                    self.logger.error(f"LLM oil analysis failed after {self.max_retries} attempts: {e}")
                    return self._fallback_to_zero_shot(processed_menu)

    def _safe_float_conversion(self, value) -> float:
        """Safely convert any value to float"""
        try:
            if isinstance(value, (int, float)):
                return float(value)
            elif isinstance(value, str):
                # Remove any non-numeric characters except decimal point
                import re
                clean_value = re.sub(r'[^\d.]', '', value)
                return float(clean_value) if clean_value else 0.0
            else:
                return 0.0
        except (ValueError, TypeError):
            return 0.0

    def _parse_response(self, response_text: str) -> Dict[str, Any]:
        try:
            data = json.loads(response_text)
        except json.JSONDecodeError as e:
            import re
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group())
            else:
                raise ValueError(f"Invalid JSON response: {e}")
        
        if "predictions" not in data:
            data["predictions"] = []
        
        # Validate and normalize predictions with robust type handling
        for prediction in data.get("predictions", []):
            if "oils" not in prediction or not prediction["oils"]:
                dish_name = prediction.get("dish", "").lower()
                if any(kw in dish_name for kw in ['juice', 'ice cream', 'shake', 'water', 'salad']):
                    prediction["oils"] = {"no_oil_required": 1.0}
                else:
                    prediction["oils"] = {
                        "sunflower_oil": 0.5,
                        "canola_oil": 0.3,
                        "vegetable_oil": 0.2
                    }
            
            # Convert all oil probabilities to floats and normalize
            oils = prediction["oils"]
            cleaned_oils = {}
            
            for oil, prob in oils.items():
                cleaned_prob = self._safe_float_conversion(prob)
                if cleaned_prob > 0:
                    cleaned_oils[oil] = cleaned_prob
            
            # Normalize probabilities to sum to 1.0
            if cleaned_oils:
                total = sum(cleaned_oils.values())
                if total > 0:
                    prediction["oils"] = {oil: round(prob/total, 3) for oil, prob in cleaned_oils.items()}
                else:
                    # Fallback if all probabilities are 0
                    prediction["oils"] = {"sunflower_oil": 1.0}
            else:
                # Fallback if no valid oils
                prediction["oils"] = {"sunflower_oil": 1.0}
        
        return data

    def _add_oils_to_menu(self, oil_analysis: Dict[str, Any], original_menu: Dict[str, Any]) -> Dict[str, Any]:
        dish_oil_map = {}
        for prediction in oil_analysis.get("predictions", []):
            dish_name = prediction.get("dish", "").lower()
            oils = prediction.get("oils", {})
            
            if oils:
                # Ensure all values are properly formatted numbers
                clean_oils = {}
                for oil, prob in oils.items():
                    clean_prob = self._safe_float_conversion(prob)
                    if clean_prob > 0:
                        clean_oils[oil] = round(clean_prob, 3)
                
                if clean_oils:
                    dish_oil_map[dish_name] = {"predicted_oils": clean_oils}
        
        result = {
            "restaurant_type": original_menu.get("restaurant_type", ""),
            "sections": []
        }
        
        for section in original_menu.get("sections", []):
            section_result = {
                "title": section.get("title", ""),
                "items": []
            }
            
            for item in section.get("items", []):
                item_with_oils = item.copy()
                dish_name = item.get("dish", "").lower()
                
                oil_data = dish_oil_map.get(dish_name)
                if oil_data:
                    item_with_oils["oil_analysis"] = oil_data
                else:
                    # Intelligent context-aware fallback
                    section_title = section.get("title", "").lower()
                    cooking_method = item.get("cookingmethod", "").lower()
                    cuisine_type = item.get("cuisinetype", "").lower()
                    
                    if any(kw in dish_name or kw in section_title 
                           for kw in ['juice', 'ice cream', 'shake', 'milk', 'beverage', 'water']):
                        item_with_oils["oil_analysis"] = {
                            "predicted_oils": {"no_oil_required": 1.0}
                        }
                    elif "indian" in cuisine_type:
                        item_with_oils["oil_analysis"] = {
                            "predicted_oils": {
                                "ghee": 0.4,
                                "sunflower_oil": 0.35,
                                "mustard_oil": 0.25
                            }
                        }
                    elif "chinese" in cuisine_type:
                        item_with_oils["oil_analysis"] = {
                            "predicted_oils": {
                                "peanut_oil": 0.4,
                                "sesame_oil": 0.35,
                                "soybean_oil": 0.25
                            }
                        }
                    elif "italian" in cuisine_type:
                        item_with_oils["oil_analysis"] = {
                            "predicted_oils": {
                                "olive_oil": 0.6,
                                "sunflower_oil": 0.25,
                                "canola_oil": 0.15
                            }
                        }
                    else:
                        item_with_oils["oil_analysis"] = {
                            "predicted_oils": {
                                "sunflower_oil": 0.4,
                                "canola_oil": 0.35,
                                "vegetable_oil": 0.25
                            }
                        }
                
                section_result["items"].append(item_with_oils)
            
            result["sections"].append(section_result)
        
        return result

def process_menu_for_oil_analysis(menu_data: Union[str, Dict[str, Any]], output_path: str = None) -> Dict[str, Any]:
    if isinstance(menu_data, str):
        with open(menu_data, 'r', encoding='utf-8') as f:
            processed_menu = json.load(f)
    elif isinstance(menu_data, dict):
        processed_menu = menu_data
    else:
        raise ValueError("menu_data must be either a file path (str) or menu dictionary (dict)")
    
    oil_engine = LLMOilInferenceEngine()
    oil_analysis_result = oil_engine.analyze_menu_oils(processed_menu)
    
    if output_path:
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(oil_analysis_result, f, ensure_ascii=False, indent=2)
        logger.info(f"Oil analysis saved to: {output_path}")
    
    return oil_analysis_result