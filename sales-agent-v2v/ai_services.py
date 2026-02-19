import os
import json
import google.generativeai as genai
from openai import OpenAI
from config import settings
from typing import Dict, List, Optional
import base64
from PIL import Image
import io
import time


# Initialize Gemini
if settings.GEMINI_API_KEY:
    genai.configure(api_key=settings.GEMINI_API_KEY)
else:
    print("Warning: GEMINI_API_KEY not set")

# Initialize OpenAI
if settings.OPENAI_API_KEY:
    openai_client = OpenAI(api_key=settings.OPENAI_API_KEY)
else:
    print("Warning: OPENAI_API_KEY not set")
    openai_client = None


class GeminiVisionService:
    """Service for image analysis using Google Gemini"""
    
    def __init__(self):
        self.model = None
        self.model_name = settings.GEMINI_MODEL
        
        if settings.GEMINI_API_KEY:
            # Build model list - try newest models first (these work with free API keys)
            model_names = [
                "gemini-2.5-flash",         # Latest fast model (recommended)
                "gemini-2.5-pro",           # Latest high-capability model
                "gemini-2.0-flash-exp",     # 2.0 Flash experimental
                "gemini-2.0-flash",         # 2.0 Flash stable
                settings.GEMINI_MODEL,      # Try configured model
                "gemini-1.5-pro",           # Fallback to older models
                "gemini-1.5-flash",
                "gemini-pro",                # Basic model
            ]
            
            # Try to list available models from API (optional - might fail)
            try:
                available_models = genai.list_models()
                vision_models = [
                    m.name.replace('models/', '') for m in available_models 
                    if 'generateContent' in m.supported_generation_methods
                ]
                if vision_models:
                    print(f"Found {len(vision_models)} available models from API")
                    # Prepend API-listed models to try them first
                    model_names = vision_models[:5] + model_names
            except Exception as e:
                print(f"Could not list models from API (this is OK): {str(e)}")
                # Continue with hardcoded model names
            
            # Remove duplicates while preserving order
            seen = set()
            model_names = [m for m in model_names if m not in seen and not seen.add(m)]
            
            for model_name in model_names:
                try:
                    # Try to create model
                    test_model = genai.GenerativeModel(model_name)
                    self.model = test_model
                    self.model_name = model_name
                    print(f"Attempting to use Gemini model: {model_name}")
                    # Don't test here - let it fail at runtime and we'll handle it
                    break
                except Exception as e:
                    # Only skip if it's a clear initialization error
                    if "not found" not in str(e).lower() and "404" not in str(e):
                        # Might be a different error, try using it anyway
                        self.model = genai.GenerativeModel(model_name)
                        self.model_name = model_name
                        print(f"Using Gemini model: {model_name} (with warnings)")
                        break
                    print(f"Model '{model_name}' not available: {str(e)}")
                    continue
            
            if self.model is None:
                print("Warning: Could not initialize any Gemini model - image analysis will be disabled")
        else:
            print("Warning: GEMINI_API_KEY not set")
    
    def analyze_image(self, image_path: str) -> Dict:
        """Analyze clothing image and extract tags"""
        if not self.model:
            print("Gemini model not initialized - check GEMINI_API_KEY")
            return {
                "category": "",
                "color": "",
                "material": "",
                "style_attributes": [],
                "pattern": "solid",
                "ai_confidence": 0.0
            }
        
        try:
            # Read image
            import PIL.Image
            img = PIL.Image.open(image_path)
            
            # Prepare prompt for clothing analysis
            prompt = """Analyze this clothing image and provide detailed information in JSON format:
{
    "category": "clothing category (e.g., blazer, pants, shirt, dress, shoes, jacket, t-shirt)",
    "color": "primary color (e.g., black, red, blue, white, navy, gray)",
    "material": "fabric/material (e.g., cotton, denim, wool, silk, leather, polyester)",
    "style": "style description (e.g., classic, modern, casual, formal, sporty)",
    "pattern": "pattern type if any (e.g., solid, striped, floral, none)",
    "confidence": 0.85
}

Be specific and accurate. Return only valid JSON, no markdown."""
            
            # Analyze image with Gemini
            # The model might not support vision - handle gracefully
            try:
                # First try with generation config
                response = self.model.generate_content([prompt, img], generation_config={
                    "temperature": 0.1,
                    "max_output_tokens": 500,
                })
            except Exception as api_error1:
                error_str = str(api_error1).lower()
                # Check if it's a model not found error
                if "404" in error_str or "not found" in error_str or "not supported" in error_str:
                    print(f"Gemini model '{self.model_name}' does not support vision or is not available.")
                    print("Falling back to basic text analysis...")
                    # Fallback: return empty but let GPT handle occasion classification
                    raise Exception("Gemini vision not available - using fallback")
                
                try:
                    # Try without generation config
                    print(f"Gemini API call with config failed, trying simpler: {str(api_error1)}")
                    response = self.model.generate_content([prompt, img])
                except Exception as api_error2:
                    error_str2 = str(api_error2).lower()
                    if "404" in error_str2 or "not found" in error_str2:
                        raise Exception("Gemini vision not available - using fallback")
                    # Try alternative format
                    print(f"Gemini API call failed, trying alternative format: {str(api_error2)}")
                    try:
                        with open(image_path, "rb") as f:
                            image_bytes = f.read()
                        image_b64 = base64.b64encode(image_bytes).decode()
                        response = genai.GenerativeModel(self.model_name).generate_content(
                            contents=[{"parts": [{"text": prompt}, {"inline_data": {"mime_type": "image/jpeg", "data": image_b64}}]}]
                        )
                    except Exception as api_error3:
                        error_str3 = str(api_error3).lower()
                        if "404" in error_str3 or "not found" in error_str3:
                            raise Exception("Gemini vision not available - using fallback")
                        print(f"All Gemini API attempts failed. Last error: {str(api_error3)}")
                        raise api_error3
            
            # Parse response
            response_text = response.text.strip()
            # Remove markdown code blocks if present
            if response_text.startswith("```json"):
                response_text = response_text[7:]
            if response_text.startswith("```"):
                response_text = response_text[3:]
            if response_text.endswith("```"):
                response_text = response_text[:-3]
            response_text = response_text.strip()
            
            result = json.loads(response_text)
            
            return {
                "category": result.get("category", "").lower().strip(),
                "color": result.get("color", "").lower().strip(),
                "material": result.get("material", "").lower().strip(),
                "style_attributes": [result.get("style", "").lower().strip()] if result.get("style") else [],
                "pattern": result.get("pattern", "solid").lower().strip(),
                "ai_confidence": float(result.get("confidence", 0.8))
            }
            
        except Exception as e:
            error_msg = str(e)
            print(f"Gemini API Error: {error_msg}")
            
            # If it's a model availability issue, return empty (will be handled by GPT fallback)
            if "not available" in error_msg.lower() or "not found" in error_msg.lower():
                print("Note: Gemini vision analysis unavailable. Using GPT-based fallback for occasion classification.")
                return {
                    "category": "",
                    "color": "",
                    "material": "",
                    "style_attributes": [],
                    "pattern": "solid",
                    "ai_confidence": 0.0
                }
            
            import traceback
            traceback.print_exc()
            return {
                "category": "",
                "color": "",
                "material": "",
                "style_attributes": [],
                "pattern": "solid",
                "ai_confidence": 0.0
            }


class GPTService:
    """Service for text analysis and outfit generation using OpenAI GPT"""
    
    def __init__(self):
        self.model = settings.OPENAI_MODEL
        self.client = openai_client
    
    def classify_occasion(self, category: str, color: str, material: str, style: str) -> Dict:
        """Classify suitable occasions for clothing item"""
        if not self.client:
            return {"occasions": ["casual"], "formality": "casual", "reasoning": "API key not configured"}
        
        try:
            # If category is empty, provide default
            if not category:
                category = "clothing item"
            if not color:
                color = "unknown"
            if not material:
                material = "unknown"
            if not style:
                style = "casual"
            
            prompt = f"""Analyze this clothing item and classify suitable occasions:
Category: {category}
Color: {color}
Material: {material}
Style: {style}

Return JSON format:
{{
    "occasions": ["work", "casual", "party", "formal", "sporty"],
    "formality": "formal" or "casual" or "semi-formal",
    "reasoning": "brief explanation"
}}

Return only valid JSON, no markdown."""
            
            # Try with timeout
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": "You are a fashion expert. Return only valid JSON."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.3,
                    max_tokens=200
                )
            except Exception as timeout_error:
                print(f"GPT API timeout, trying with gpt-3.5-turbo: {str(timeout_error)}")
                # Fallback to faster model
                response = self.client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[
                        {"role": "system", "content": "You are a fashion expert. Return only valid JSON."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.3,
                    max_tokens=200
                )
            
            result_text = response.choices[0].message.content.strip()
            # Clean JSON
            if result_text.startswith("```json"):
                result_text = result_text[7:]
            if result_text.startswith("```"):
                result_text = result_text[3:]
            if result_text.endswith("```"):
                result_text = result_text[:-3]
            result_text = result_text.strip()
            
            result = json.loads(result_text)
            
            return {
                "occasions": result.get("occasions", []),
                "formality": result.get("formality", "casual"),
                "reasoning": result.get("reasoning", "")
            }
            
        except Exception as e:
            print(f"GPT API Error (Occasion): {str(e)}")
            import traceback
            traceback.print_exc()
            # Return default based on category
            formality = "formal" if any(word in category.lower() for word in ["suit", "blazer", "dress", "formal"]) else "casual"
            return {
                "occasions": ["casual", "work"] if formality == "casual" else ["work", "formal"],
                "formality": formality,
                "reasoning": f"Default classification based on category: {category}"
            }
    
    def check_outfit_compatibility(self, items: List[Dict]) -> Dict:
        """Check if outfit items are compatible"""
        if not self.client:
            return {"compatibility_score": 70.0, "reasoning": "API not configured", "suggestions": []}
        
        try:
            items_description = "\n".join([
                f"- {item.get('category', 'item')} ({item.get('color', 'unknown')} {item.get('material', '')}) - {item.get('formality', 'casual')}"
                for item in items
            ])
            
            prompt = f"""
            Analyze if these clothing items work well together:
            {items_description}
            
            Return JSON:
            {{
                "compatibility_score": 0-100,
                "reasoning": "explanation of compatibility",
                "suggestions": ["improvement tips if any"]
            }}
            
            Return only valid JSON, no markdown.
            """
            
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": "You are a fashion stylist. Return only valid JSON."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.5,
                    max_tokens=300
                )
            except Exception as timeout_error:
                print(f"GPT API timeout, trying gpt-3.5-turbo: {str(timeout_error)}")
                response = self.client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[
                        {"role": "system", "content": "You are a fashion stylist. Return only valid JSON."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.5,
                    max_tokens=300
                )
            
            result_text = response.choices[0].message.content.strip()
            # Clean JSON
            if result_text.startswith("```json"):
                result_text = result_text[7:]
            if result_text.startswith("```"):
                result_text = result_text[3:]
            if result_text.endswith("```"):
                result_text = result_text[:-3]
            result_text = result_text.strip()
            
            result = json.loads(result_text)
            
            return {
                "compatibility_score": float(result.get("compatibility_score", 70)),
                "reasoning": result.get("reasoning", ""),
                "suggestions": result.get("suggestions", [])
            }
            
        except Exception as e:
            print(f"GPT API Error (Compatibility): {str(e)}")
            return {
                "compatibility_score": 70.0,
                "reasoning": "Unable to analyze compatibility",
                "suggestions": []
            }
    
    def generate_outfit(self, wardrobe_items: List[Dict], context: Dict) -> Dict:
        """Generate outfit based on context"""
        if not self.client:
            # Fallback: return basic outfit
            if wardrobe_items:
                categories = [item.get('category', 'item') for item in wardrobe_items[:4] if item.get('category')]
                return {
                    "suggested_categories": categories or ['top', 'bottom'],
                    "reasoning": "Basic outfit - API not configured",
                    "compatibility_score": 70.0
                }
            return {
                "suggested_categories": [],
                "reasoning": "API not configured",
                "compatibility_score": 0.0
            }
        
        try:
            context_type = context.get("type", "general")
            context_data = context.get("data", {})
            
            # Format wardrobe items
            items_str = "\n".join([
                f"- {item.get('category', 'item')} ({item.get('color', 'unknown')}, {item.get('formality', 'casual')}) - Occasions: {', '.join(item.get('occasions', []))}"
                for item in wardrobe_items[:20]  # Limit to 20 items
            ])
            
            # Build context prompt
            if context_type == "weather":
                temp = context_data.get("temperature", 20)
                condition = context_data.get("condition", "clear")
                prompt = f"""
                Generate a complete outfit for this weather:
                Temperature: {temp}°C
                Condition: {condition}
                
                Available wardrobe:
                {items_str}
                
                Return JSON:
                {{
                    "items": ["item_category_1", "item_category_2", ...],
                    "reasoning": "why this outfit works for the weather",
                    "compatibility_score": 0-100
                }}
                
                Select items that match the weather. Return only valid JSON, no markdown.
                """
            elif context_type == "event":
                event = context_data.get("event", "casual")
                prompt = f"""
                Generate a complete outfit for this event:
                Event: {event}
                
                Available wardrobe:
                {items_str}
                
                Return JSON:
                {{
                    "items": ["item_category_1", "item_category_2", ...],
                    "reasoning": "why this outfit works for the event",
                    "compatibility_score": 0-100
                }}
                
                Select items appropriate for the event. Return only valid JSON, no markdown.
                """
            elif context_type == "mood":
                mood = context_data.get("mood", "casual")
                prompt = f"""
                Generate a complete outfit matching this mood:
                Mood: {mood}
                
                Available wardrobe:
                {items_str}
                
                Return JSON:
                {{
                    "items": ["item_category_1", "item_category_2", ...],
                    "reasoning": "why this outfit matches the mood",
                    "compatibility_score": 0-100
                }}
                
                Select items that match the mood. Return only valid JSON, no markdown.
                """
            else:
                prompt = f"""
                Generate a stylish complete outfit from this wardrobe:
                {items_str}
                
                Return JSON:
                {{
                    "items": ["item_category_1", "item_category_2", ...],
                    "reasoning": "why this outfit works",
                    "compatibility_score": 0-100
                }}
                
                Create a well-coordinated outfit. Return only valid JSON, no markdown.
                """
            
            # Try with gpt-4 first, fallback to gpt-3.5-turbo if timeout
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": "You are a professional fashion stylist. Return only valid JSON."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.7,
                    max_tokens=500
                )
            except Exception as timeout_error:
                print(f"GPT-4 timeout, trying gpt-3.5-turbo: {str(timeout_error)}")
                response = self.client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[
                        {"role": "system", "content": "You are a professional fashion stylist. Return only valid JSON."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.7,
                    max_tokens=500
                )
            
            result_text = response.choices[0].message.content.strip()
            # Clean JSON
            if result_text.startswith("```json"):
                result_text = result_text[7:]
            if result_text.startswith("```"):
                result_text = result_text[3:]
            if result_text.endswith("```"):
                result_text = result_text[:-3]
            result_text = result_text.strip()
            
            result = json.loads(result_text)
            
            return {
                "suggested_categories": result.get("items", []),
                "reasoning": result.get("reasoning", ""),
                "compatibility_score": float(result.get("compatibility_score", 75))
            }
            
        except Exception as e:
            print(f"GPT API Error (Outfit Generation): {str(e)}")
            import traceback
            traceback.print_exc()
            # Fallback: return basic outfit from available items
            if wardrobe_items:
                categories = [item.get('category', 'item') for item in wardrobe_items[:4] if item.get('category')]
                if not categories:
                    categories = ['top', 'bottom', 'shoes']  # Default categories
                return {
                    "suggested_categories": categories,
                    "reasoning": "Basic outfit generated from available wardrobe items",
                    "compatibility_score": 70.0
                }
            return {
                "suggested_categories": [],
                "reasoning": "Unable to generate outfit - no items available",
                "compatibility_score": 0.0
            }
    
    def generate_styling_recommendations(self, item: Dict, wardrobe_items: List[Dict]) -> List[Dict]:
        """Generate styling recommendations for underutilized items"""
        if not self.client:
            return []
        
        try:
            item_desc = f"{item.get('category', 'item')} ({item.get('color', 'unknown')}, {item.get('formality', 'casual')})"
            wardrobe_str = "\n".join([
                f"- {w.get('category', 'item')} ({w.get('color', 'unknown')})"
                for w in wardrobe_items[:15]
            ])
            
            prompt = f"""
            This item hasn't been worn recently: {item_desc}
            
            Available wardrobe to pair with it:
            {wardrobe_str}
            
            Generate 3 styling recommendations. Return JSON:
            {{
                "recommendations": [
                    {{
                        "outfit": ["item1", "item2", "item3"],
                        "reasoning": "why this works"
                    }}
                ]
            }}
            
            Return only valid JSON, no markdown.
            """
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a fashion stylist. Return only valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=400,
                timeout=30.0  # 30 second timeout
            )
            
            result_text = response.choices[0].message.content.strip()
            # Clean JSON
            if result_text.startswith("```json"):
                result_text = result_text[7:]
            if result_text.startswith("```"):
                result_text = result_text[3:]
            if result_text.endswith("```"):
                result_text = result_text[:-3]
            result_text = result_text.strip()
            
            result = json.loads(result_text)
            return result.get("recommendations", [])
            
        except Exception as e:
            print(f"GPT API Error (Styling): {str(e)}")
            return []

