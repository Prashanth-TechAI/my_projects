import os, json, time, logging, re
from typing import Dict, Any, List
from groq import Groq
from configs.config import Settings
from fallbacks.RuleMenuParser import parse_menu_sections
from utils.groq_rate_limiter import groq_api_call


settings = Settings()

DEFAULT_MODEL = settings.LLM_PARSER_MODEL
REQ_TIMEOUT_S = settings.LLM_PARSER_REQ_TIMEOUT_S
MAX_RETRIES = settings.LLM_PARSER_MAX_RETRIES
RETRY_BACKOFF = settings.LLM_PARSER_RETRY_BACKOFF

log = logging.getLogger("Menu-Parser")
if not log.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("%(asctime)s - %(levelname)s - %(message)s"))
    log.addHandler(h)
log.setLevel(logging.INFO)

def _client() -> Groq:
    key = os.getenv("GROQ_API_KEY")
    if not key:
        raise RuntimeError("GROQ credentials are not set, please check the config file")
    return Groq(api_key=key)

def _number_lines(text: str) -> str:
    lines = [ln for ln in (text or "").splitlines() if ln.strip()]
    return "\n".join(f"{i}: {ln}" for i, ln in enumerate(lines))

_ws = re.compile(r"\s+")
def _compact(s: str) -> str:
    return _ws.sub(" ", (s or "").strip())

_QTY = re.compile(
    r"""(?ix)
    \b(\d+)\s*
    (
        pcs?|pieces?|pc|nos?|no|egg|eggs|ml|l|ltr|g|gm|gms|kg|kgs|oz|lb|lbs|
        bowl|bowls|plate|plates|bottle|bottles|cup|cups|glass|glasses|mug|mugs|
        slice|slices|stick|sticks|wing|wings|leg|legs|thigh|thighs|
        roti|rotis|chapati|chapatis|idli|idlis|dosa|dosas|paratha|parathas|vada|vadas|
        naan|naans|puri|puris|samosa|samosas|kachori|kachoris|
        dumpling|dumplings|momo|momos|roll|rolls|wrap|wraps|
        serving|servings|portion|portions|half|quarter|full|
        inch|inches|cm|meter|metres|feet|ft
    )
    \b
    """
)

def _protect_qty(text: str) -> str:
    if not text:
        return ""
    def _wrap(m: re.Match) -> str:
        return f"<<QTY:{m.group(1)} {m.group(2).lower()}>>"
    return _QTY.sub(_wrap, text)

def _restore_qty(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"<<QTY:([0-9]+)\s+([^>]+)>>", r"\1 \2", text)

_PRICE_TOKEN = re.compile(
    r"""(?ix)
    (?:
        [₹$€£¥₩₪₽¢][\s]*\d{1,6}(?:[.,]\d{1,3})?
        |
        (?:rs\.?|inr|usd|eur|gbp|jpy|krw|cny|aud|cad)\s*\d{1,6}(?:[.,]\d{1,3})?
        |
        \b\d{2,5}[.,]\d{2}\b
        |
        \d{1,5}\s*(?:/-|only|each|per|ea)
        |
        \b(?:free|complimentary|gratis)\b
    )
    (?:\s*(?:/-|only|each|per|ea|approx|approximately))?
    """
)

def _strip_price(text: str) -> str:
    if not text:
        return ""
    t = _protect_qty(text)
    t = _PRICE_TOKEN.sub("", t)
    t = re.sub(r"\(\s*(?:[₹$€£¥₩₪₽¢]|\b(?:rs\.?|inr|usd|eur|gbp)\b)\s*\d+(?:[.,]\d{1,3})?\s*\)", " ", t, flags=re.I)
    t = re.sub(r"\s*/-\s*", " ", t)
    t = re.sub(r"\s*[₹$€£¥₩₪₽¢]\s*", " ", t)
    t = _restore_qty(t)
    t = re.sub(r"\(\s*\)", "", t)
    return _compact(t)

def _safe_json_loads(s: str) -> Dict[str, Any]:
    try:
        return json.loads(s)
    except Exception:
        start, end = s.find("{"), s.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(s[start:end+1])
        raise

LLM_PARSER_PROMPT = """You are an expert global menu parser agent and spell corrector with comprehensive knowledge of cuisines from around the world.

CONTEXT: This system processes menus from restaurants worldwide. The input text may contain OCR errors and spelling mistakes.

PRIMARY GOALS:
1. RESTAURANT NAME: Extract from text if present (usually at top/prominent). Return null if not found.
   - Ignore generic phrases like "PURE VEG", "HALAL", "KOSHER", "ORGANIC", etc.
   - Look for actual business names, not descriptive banners.
2. RESTAURANT TYPE: Determine from menu content ("fast_food", "casual_dining", "fine_dining", "cafe", "pizzeria", "chinese_restaurant", "indian_restaurant", "mexican_restaurant", "japanese_restaurant", "italian_restaurant", "pub", "takeaway", "bakery", "food_truck", "buffet", otherwise null)
3. SECTIONS: Organize into logical sections with CORRECTED dish names and descriptions.

CRITICAL SPELLING CORRECTION RULES:
- AUTOMATICALLY correct obvious OCR and spelling errors in dish names
- Use your knowledge of food names to fix mistakes:
  * "Lchicken" → "Chicken"
  * "Cocktalls" → "Cocktails" 
  * "Lice-Cream" → "Ice Cream"
  * "Chocolet" → "Chocolate"
  * "Bonana" → "Banana"
  * "Coconat" → "Coconut"
  * "Friec" → "Fried"
  * "1amb" → "Lamb"
  * "LLamb" → "Lamb"
  * Numbers mixed with letters → Fix intelligently
- Apply your vast food knowledge to correct misspellings
- Preserve intentional dish names (like "Chicken 65", brand names)

TEXT PROCESSING RULES:
- Remove ALL prices, currency symbols, and price-related text completely
- Keep quantities that are part of dish description (e.g., "12 oz steak", "6-piece wings")
- Remove menu item numbers (like "1. Pasta", "2. Pizza") but keep dish-specific numbers
- Extract meaningful descriptions from the menu text, not placeholder text
- Clean and format descriptions naturally - NO placeholder text like "string|null"

DESCRIPTION EXTRACTION:
- Look for actual descriptions in the menu text
- If no description available, use null (not "string|null")
- Extract ingredients, preparation methods, or serving details when available
- Examples: "6 pieces", "with fries", "spicy sauce", "grilled to perfection"

RETURN FORMAT - Strict JSON only:
{
  "restaurant_name": "string|null",
  "restaurant_type": "string|null", 
  "sections": [
    {
      "title": "string",
      "items": [
        {"dish": "corrected_dish_name", "description": "actual_description_or_null"}
      ]
    }
  ]
}

KNOWN SECTION TITLES (use as hints):
<<KNOWN_TITLES>>

MENU TEXT TO PARSE (with potential OCR errors to correct):
<<NUMBERED_MENU>>"""

def _fallback_parse(blocks: List[Dict[str, str]]) -> Dict[str, Any]:
    """
    Enhanced rule-based fallback that works as intelligently as LLM
    """
    try:
        log.info("Initializing intelligent rule-based parser...")
        
        converted_sections = []
        for b in blocks:
            lines = []
            for ln in (b.get("text") or "").splitlines():
                if ln.strip():
                    lines.append(ln.strip())
            converted_sections.append({
                "title": b.get("title", "").strip(),
                "lines": lines
            })

        rule_out = parse_menu_sections(converted_sections)
        
        restaurant_name = rule_out.get("restaurant_name")
        restaurant_type = rule_out.get("restaurant_type")
        
        if not restaurant_type:
            all_text = " ".join([
                b.get("text", "") for b in blocks
            ]).lower()
            
            if any(word in all_text for word in ["pizza", "burger", "fries", "combo", "drive"]):
                restaurant_type = "fast_food"
            elif any(word in all_text for word in ["coffee", "latte", "cappuccino", "espresso"]):
                restaurant_type = "cafe"
            elif any(word in all_text for word in ["curry", "biryani", "tandoor", "masala", "dal"]):
                restaurant_type = "indian_restaurant"
            elif any(word in all_text for word in ["noodles", "fried rice", "dim sum", "wok"]):
                restaurant_type = "chinese_restaurant"
            elif any(word in all_text for word in ["sushi", "ramen", "tempura", "yakitori"]):
                restaurant_type = "japanese_restaurant"
            elif any(word in all_text for word in ["pasta", "risotto", "lasagna", "gelato"]):
                restaurant_type = "italian_restaurant"
            elif any(word in all_text for word in ["taco", "burrito", "quesadilla", "salsa"]):
                restaurant_type = "mexican_restaurant"
            else:
                restaurant_type = "casual_dining"
        
        log.info(f"Rule-based parser completed: {rule_out.get('total_items', 0)} items, type: {restaurant_type}")
        
        return {
            "restaurant_name": restaurant_name,
            "restaurant_type": restaurant_type,
            "sections": rule_out.get("sections", [])
        }
        
    except Exception as e:
        log.error(f"Rule-based fallback failed: {e}")
        return {
            "restaurant_name": None,
            "restaurant_type": "casual_dining",
            "sections": []
        }
        
@groq_api_call
def parse_menu_slim(blocks: List[Dict[str, str]], model: str = DEFAULT_MODEL) -> Dict[str, Any]:
    known_titles = [b.get("title", "").strip() for b in blocks if b.get("title")]
    known_titles = [t for t in known_titles if t and len(t) > 1]
    
    merged_text = "\n\n".join(b["text"] for b in blocks if b.get("text"))
    numbered = _number_lines(merged_text)

    content = (
        LLM_PARSER_PROMPT
        .replace("<<KNOWN_TITLES>>", ", ".join(known_titles) if known_titles else "None detected")
        .replace("<<NUMBERED_MENU>>", numbered)
    )

    messages = [
        {
            "role": "system", 
            "content": "You are an expert menu parser and spell corrector. Use your comprehensive knowledge of food names and cuisines to correct OCR errors and spelling mistakes. Extract real descriptions from menu text. Return only valid JSON."
        },
        {"role": "user", "content": content},
    ]

    data = None
    
    try:
        cli = _client()
    except Exception as e:
        log.error(f"Failed to initialize client: {e}")
        return _fallback_parse(blocks)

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
            processing_time = time.time() - t0
            log.info(f"LLM parsing completed in {processing_time:.2f}s (model={model})")
            
            text = resp.choices[0].message.content or "{}"
            data = _safe_json_loads(text)
            break
            
        except Exception as e:
            if attempt < MAX_RETRIES:
                wait = RETRY_BACKOFF ** (attempt - 1)
                log.warning(f"LLM Parser failed (attempt {attempt}/{MAX_RETRIES}): {e}. Retrying in {wait:.1f}s")
                time.sleep(wait)
            else:
                log.error(f"LLM Parser failed after {MAX_RETRIES} attempts: {e}")

    if data is None:
        log.warning("Initializing rule-based parser")
        return _fallback_parse(blocks)

    out = {"restaurant_name": None, "restaurant_type": None, "sections": []}

    rn = data.get("restaurant_name")
    if isinstance(rn, str):
        rn = _compact(_strip_price(rn)) or None
        if rn and rn.upper() in {
            "PURE VEG", "VEG ONLY", "NONVEG ONLY", "HALAL", "KOSHER", "ORGANIC",
            "FRESH", "HOMEMADE", "AUTHENTIC", "TRADITIONAL", "JHATKA", "VEGETARIAN"
        }:
            rn = None
    out["restaurant_name"] = rn

    rt = data.get("restaurant_type")
    if isinstance(rt, str):
        rt = _compact(_strip_price(rt)) or None
    out["restaurant_type"] = rt

    for sec in data.get("sections", []):
        title = sec.get("title", "") or "Menu Items"
        title = _compact(_strip_price(title)) or "Menu Items"

        items_out = []
        for it in sec.get("items", []):
            dish = _compact(_strip_price(it.get("dish", "")))
            if not dish or len(dish) < 2:
                continue
                
            desc_raw = it.get("description")
            desc = None
            if isinstance(desc_raw, str):
                desc = _compact(_strip_price(desc_raw))
                if desc and desc not in ["string|null", "null", "N/A", "n/a", "None"]:
                    if len(desc) > 1:
                        desc = desc
                    else:
                        desc = None
                else:
                    desc = None
            
            items_out.append({"dish": dish, "description": desc})

        if items_out:
            out["sections"].append({"title": title, "items": items_out})

    return out

def validate_parsed_menu(parsed_menu: Dict[str, Any]) -> Dict[str, Any]:
    stats = {
        "total_sections": len(parsed_menu.get("sections", [])),
        "total_items": 0,
        "sections_with_titles": 0,
        "items_with_descriptions": 0,
        "restaurant_identified": parsed_menu.get("restaurant_name") is not None,
        "restaurant_type_identified": parsed_menu.get("restaurant_type") is not None
    }
    
    for section in parsed_menu.get("sections", []):
        if section.get("title") and section["title"] != "Menu Items":
            stats["sections_with_titles"] += 1
            
        for item in section.get("items", []):
            stats["total_items"] += 1
            if item.get("description"):
                stats["items_with_descriptions"] += 1
    
    return stats