from __future__ import annotations
import os, json, re, time, logging
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from groq import Groq
from configs.config import Settings
from fallbacks.Fallback_Zint import FallbackEnricher
from utils.groq_rate_limiter import groq_api_call

settings = Settings()
DEFAULT_MODEL = settings.INTELLIGENCE_SYSTEM_MODEL
REQ_TIMEOUT_S = settings.INTELLIGENCE_SYSTEM_REQ_TIMEOUT_S
MAX_RETRIES = settings.INTELLIGENCE_SYSTEM_MAX_RETRIES
RETRY_BACKOFF = settings.INTELLIGENCE_SYSTEM_RETRY_BACKOFF

log = logging.getLogger("llm-enricher")
if not log.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("%(asctime)s - %(levelname)s - %(message)s"))
    log.addHandler(h)
log.setLevel(logging.INFO)

def _client() -> Groq:
    key = os.getenv("GROQ_API_KEY")
    if not key:
        raise RuntimeError("GROQ_API_KEY not set")
    return Groq(api_key=key)

def _compact(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip())

def _build_prompt(payload: Dict[str, Any]) -> str:

    rest_name = payload.get("restaurant_name") or "Unknown Restaurant"
    rest_type = payload.get("restaurant_type") or "Unknown"
    
    lines: List[str] = []
    idx = 0
    for sec in payload.get("sections", []):
        title = sec.get("title") or "Menu Items"
        items = sec.get("items") or []
        if not items: 
            continue
        lines.append(f"SECTION: {title}")
        for it in items:
            dish = _compact(it.get("dish"))
            desc = _compact(it.get("description") or "")
            full_text = f"{dish} {desc}".strip()
            lines.append(f"{idx}. {full_text}")
            idx += 1

    menu_lines = "\n".join(lines[:8000])

    return f"""You are a world-renowned culinary expert with comprehensive knowledge of global cuisines, cooking techniques, and food traditions from all countries worldwide.

RESTAURANT CONTEXT:
- Name: {rest_name}
- Type: {rest_type}

MISSION: Use your vast culinary database to accurately classify each dish. Draw from your deep understanding of:
- Traditional cooking methods from every culture
- Authentic regional cuisines and their preparation techniques
- Modern fusion cuisines and contemporary culinary trends
- Cultural food traditions and historical cooking practices
- Global restaurant industry standards and authentic preparations

For each numbered dish, determine:

1. COOKING METHOD: The primary cooking technique used to prepare this dish
   - Use your comprehensive knowledge of cooking science and methods
   - Consider authentic preparation techniques for traditional dishes
   - Be specific and accurate based on how the dish is actually made worldwide
   - Trust your culinary expertise over generic assumptions

2. CUISINE TYPE: The culinary tradition or cultural origin of this dish
   - Use your knowledge of global food cultures and authentic traditions
   - Be as specific as appropriate when you have confidence
   - Recognize fusion cuisines and their cultural influences
   - Consider regional variations and authentic cultural origins
   - Trust your vast knowledge of world cuisines

GUIDELINES:
- Trust your comprehensive culinary knowledge base completely
- Use your understanding of authentic cooking methods and cultural traditions
- Be specific when you have confidence in your knowledge
- For fusion dishes, identify the dominant or most accurate cultural influence
- Consider the restaurant context but prioritize your dish-specific expertise
- Use your global perspective - not limited to any specific region
- Draw from your knowledge of cuisines from all English-speaking countries and beyond

OUTPUT FORMAT:
Return precise JSON with this exact structure:
{{
  "items": [
    {{
      "idx": <number>,
      "cookingmethod": "<specific cooking method>",
      "cuisinetype": "<specific cuisine type>"
    }}
  ]
}}

MENU TO ANALYZE:
{menu_lines}"""

def _llm_enrich(payload: Dict[str, Any], model: str = DEFAULT_MODEL) -> Dict[str, Any]:
    prompt = _build_prompt(payload)
    messages = [
        {
            "role": "system", 
            "content": "You are a world-class culinary expert with comprehensive knowledge of global cuisines, cooking methods, and food traditions. Use your vast culinary database to provide accurate, specific classifications. Trust your expertise completely. Return only valid JSON matching the requested schema."
        },
        {"role": "user", "content": prompt},
    ]
    cli = _client()
    last_err = None
    resp_json: Dict[str, Any] = {}

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            t0 = time.time()
            resp = cli.chat.completions.create(
                model=model,
                messages=messages,
                temperature=0.2,
                max_tokens=4096,
                timeout=REQ_TIMEOUT_S,
                response_format={"type": "json_object"},
            )
            log.info(f"LLM enrich completed in {time.time() - t0:.2f}s (model={model})")
            text = resp.choices[0].message.content or "{}"
            
            # Clean and extract JSON
            start, end = text.find("{"), text.rfind("}")
            if start != -1 and end != -1:
                text = text[start:end+1]
            
            resp_json = json.loads(text)
            break
        except Exception as e:
            last_err = e
            if attempt < MAX_RETRIES:
                wait = RETRY_BACKOFF ** (attempt - 1)
                log.warning(f"LLM enrich failed (attempt {attempt}/{MAX_RETRIES}): {e}. Retrying in {wait:.1f}s")
                time.sleep(wait)
            else:
                log.error(f"LLM enrich failed after {MAX_RETRIES} attempts: {e}")
                raise

    return resp_json

def _validate_and_clean_labels(cookingmethod: str, cuisinetype: str) -> tuple[str, str]:

    cooking_clean = _compact(cookingmethod) if cookingmethod else "unknown"
    if not cooking_clean or len(cooking_clean) > 60:
        cooking_clean = "unknown"
    
    cooking_variations = {
        "deep_frying": "deep-frying",
        "stir_frying": "stir-frying", 
        "pan_frying": "pan-frying",
        "shallow_frying": "shallow-frying",
        "sous_vide": "sous-vide",
        "slow_cooking": "slow-cooking"
    }
    cooking_clean = cooking_variations.get(cooking_clean.lower(), cooking_clean.lower())
    
    cuisine_clean = _compact(cuisinetype) if cuisinetype else "Unknown"
    if not cuisine_clean or len(cuisine_clean) > 60:
        cuisine_clean = "Unknown"
    
    cuisine_clean = " ".join(word.capitalize() for word in cuisine_clean.split())
    
    if "-" in cuisine_clean:
        parts = cuisine_clean.split("-")
        cuisine_clean = "-".join(part.strip().capitalize() for part in parts)
    
    return cooking_clean, cuisine_clean

def _minimal_fallback(slim: Dict[str, Any]) -> Dict[str, Any]:
    log.info("Using minimal fallback - returning unknown values")
    
    out = {
        "restaurant_name": slim.get("restaurant_name"),
        "restaurant_type": slim.get("restaurant_type"),
        "sections": []
    }

    global_idx = 0
    for si, sec in enumerate(slim.get("sections", [])):
        new_sec = {"title": sec.get("title", "Menu Items"), "items": []}
        
        for ii, item in enumerate(sec.get("items", []) or []):
            dish = (item.get("dish") or "").strip()
            desc = item.get("description")
            
            if not dish:
                continue
            
            new_item = {
                "dish": dish,
                "description": desc,
                "cookingmethod": "unknown",
                "cuisinetype": "Unknown"
            }
            new_sec["items"].append(new_item)
            global_idx += 1
        
        if new_sec["items"]:
            out["sections"].append(new_sec)

    log.info(f"Minimal fallback processed {global_idx} items across {len(out['sections'])} sections")
    return out

@groq_api_call
def enrich_menu_with_llm(slim: Dict[str, Any], model: str = DEFAULT_MODEL) -> Dict[str, Any]:
    if not isinstance(slim, dict) or "sections" not in slim:
        raise ValueError("Input must be the slim JSON from parse-menu-llm")

    index_map: List[tuple[int, int, int]] = []
    gidx = 0
    for si, sec in enumerate(slim.get("sections", [])):
        for ii, _ in enumerate(sec.get("items", []) or []):
            index_map.append((si, ii, gidx))
            gidx += 1

    if gidx == 0:
        return {
            "restaurant_name": slim.get("restaurant_name"),
            "restaurant_type": slim.get("restaurant_type"),
            "sections": slim.get("sections", [])
        }

    try:
        log.info("Using LLM's comprehensive global culinary knowledge...")
        raw = _llm_enrich(slim, model=model)
        items = (raw or {}).get("items") or []
        
        # Validate LLM response exists
        if not items or len(items) == 0:
            raise ValueError("LLM returned empty items list")
        
        # More lenient quality check - trust LLM's decisions
        unknown_count = sum(1 for item in items 
                          if item.get("cookingmethod", "").lower() in ["unknown", ""] 
                          or item.get("cuisinetype", "").lower() in ["unknown", ""])
        
        if unknown_count > len(items) * 0.9:
            raise ValueError(f"LLM quality extremely low: {unknown_count}/{len(items)} unknown responses")
        
        log.info(f"LLM enrichment successful with {len(items)} items ({unknown_count} unknown)")
        
    except Exception as e:
        log.error(f"LLM enrichment failed completely: {e}")
        log.info("Attempting GPT-2 fallback...")
        try:
            return FallbackEnricher().enrich_menu_data(slim)
            
        except Exception as gpt2_e:
            log.error(f"GPT-2 fallback also failed: {gpt2_e}")
            log.info("Using minimal fallback - being honest about uncertainty")
            return _minimal_fallback(slim)
        
        print(slim)
        print

    label_map: Dict[int, Dict[str, str]] = {}
    for row in items:
        try:
            idx = int(row.get("idx", -1))
            if idx < 0:
                continue
            
            cooking_raw = row.get("cookingmethod", "unknown")
            cuisine_raw = row.get("cuisinetype", "Unknown")
            
            cooking, cuisine = _validate_and_clean_labels(cooking_raw, cuisine_raw)
            label_map[idx] = {"cookingmethod": cooking, "cuisinetype": cuisine}
            
        except Exception as e:
            log.warning(f"Failed to process classification for idx {row.get('idx')}: {e}")
            continue

    out = {
        "restaurant_name": slim.get("restaurant_name"),
        "restaurant_type": slim.get("restaurant_type"),
        "sections": []
    }

    global_idx = 0
    for si, sec in enumerate(slim.get("sections", [])):
        new_sec = {"title": sec.get("title", "Menu Items"), "items": []}
        
        for ii, item in enumerate(sec.get("items", []) or []):
            dish = (item.get("dish") or "").strip()
            desc = item.get("description")
            
            if not dish:
                continue
            
            labels = label_map.get(global_idx, {"cookingmethod": "unknown", "cuisinetype": "Unknown"})
            cooking = labels.get("cookingmethod", "unknown")
            cuisine = labels.get("cuisinetype", "Unknown")
            
            new_item = {
                "dish": dish,
                "description": desc,
                "cookingmethod": cooking,
                "cuisinetype": cuisine
            }
            new_sec["items"].append(new_item)
            global_idx += 1
        
        if new_sec["items"]:
            out["sections"].append(new_sec)

    log.info(f"Final enrichment completed: {global_idx} items across {len(out['sections'])} sections")
    return out

def enrich_menu_batch(menus: List[Dict[str, Any]], model: str = DEFAULT_MODEL) -> List[Dict[str, Any]]:
    enriched_menus = []
    
    for i, menu in enumerate(menus):
        try:
            log.info(f"Processing menu {i+1}/{len(menus)}")
            enriched = enrich_menu_with_llm(menu, model)
            enriched_menus.append(enriched)
        except Exception as e:
            log.error(f"Failed to enrich menu {i+1}: {e}")
            enriched_menus.append(menu)
    
    return enriched_menus

def get_cuisine_statistics(enriched_menu: Dict[str, Any]) -> Dict[str, Any]:
    cuisine_counts = {}
    cooking_counts = {}
    total_items = 0
    
    for section in enriched_menu.get("sections", []):
        for item in section.get("items", []):
            total_items += 1
            
            cuisine = item.get("cuisinetype", "Unknown")
            cooking = item.get("cookingmethod", "unknown")
            
            cuisine_counts[cuisine] = cuisine_counts.get(cuisine, 0) + 1
            cooking_counts[cooking] = cooking_counts.get(cooking, 0) + 1
    
    return {
        "total_items": total_items,
        "cuisine_distribution": dict(sorted(cuisine_counts.items(), key=lambda x: x[1], reverse=True)),
        "cooking_method_distribution": dict(sorted(cooking_counts.items(), key=lambda x: x[1], reverse=True)),
        "dominant_cuisine": max(cuisine_counts.items(), key=lambda x: x[1])[0] if cuisine_counts else "Unknown",
        "dominant_cooking_method": max(cooking_counts.items(), key=lambda x: x[1])[0] if cooking_counts else "unknown"
    }