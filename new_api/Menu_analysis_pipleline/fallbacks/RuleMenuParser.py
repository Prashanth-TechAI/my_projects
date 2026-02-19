from __future__ import annotations
import re
from typing import Any, Dict, List, Optional, Tuple, Union

MIN_LINE_LEN = 2
INDENT_THRESHOLD = 0.02
MAX_HEADER_LEN = 80
MERGE_DUP_HEADERS = True
ALLOW_SYNTH_ITEM = True
DROP_NUMERIC_TITLES = False
MAX_TITLE_AS_DISH_LEN = 60

SPACE = re.compile(r"\s+")
DOTS = re.compile(r"\.{2,}")
URL_PAT = re.compile(r"(?i)\b(?:https?://|www\.)\S+")
PHONE_PAT = re.compile(r"(?:(?:\+?\d{1,3}[\s\-]?)?(?:\d{3,4}[\s\-]?){2,3}\d{3,4})")
PROMO_PAT = re.compile(r"(?i)\b(no\s*minimum|open\s*\d|order\s*now|delivery\s+available|selected\s+area|free\s+delivery|download\s+app|call\s+now|book\s+table|reserve\s+now)\b")

# Enhanced price pattern
PRICE_TOKEN = re.compile(r"""(?ix)
    (?:
        [₹$€£¥₩₪₽¢][\s]*\d+(?:[.,]\d{1,3})?
        |
        (?:rs\.?|inr|usd|eur|gbp|jpy|krw|cny|aud|cad|aed|sgd|hkd|myr|thb|php)[\s]*\d+(?:[.,]\d{1,3})?
        |
        \b\d{2,5}[.,]\d{2}\b
        |
        \d{1,5}\s*(?:/-|only|each|per|ea|approx|approximately|onwards|upwards)
        |
        \b(?:free|complimentary|gratis|no\s*charge)\b
        |
        \d+\s*(?:cents?|paise|sen|fils|satang|centavos)
    )
""")

NUMERIC_ONLY = re.compile(r"^\s*(?:[₹$€£¥₩₪₽¢]|rs\.?|\d+[.,]\d{2}|\d{1,5}\s*/-)\s*$", re.I)

RESTAURANT_TYPE_PATTERNS = {
    "fast_food": re.compile(r"(?i)\b(fast\s*food|quick\s*service|drive\s*thru|mcdonalds?|kfc|subway|burger\s*king|pizza\s*hut|dominos?|quick\s*bite|express|rapid)\b"),
    "casual_dining": re.compile(r"(?i)\b(casual\s*dining|family\s*restaurant|diner|bistro|grill|tavern|brasserie|eatery|restaurant)\b"),
    "fine_dining": re.compile(r"(?i)\b(fine\s*dining|upscale|premium|gourmet|luxury|michelin|starred|haute\s*cuisine|elegant)\b"),
    "cafe": re.compile(r"(?i)\b(cafe|coffee\s*shop|coffeehouse|starbucks|costa|espresso\s*bar|java|brew|roastery)\b"),
    "pizzeria": re.compile(r"(?i)\b(pizza|pizzeria|pizza\s*place|pizza\s*hut|dominos?)\b"),
    "chinese_restaurant": re.compile(r"(?i)\b(chinese|asian\s*cuisine|oriental|dim\s*sum|wok|szechuan|cantonese|mandarin)\b"),
    "indian_restaurant": re.compile(r"(?i)\b(indian|curry\s*house|tandoor|spice|masala|biryani|punjabi|south\s*indian|north\s*indian)\b"),
    "mexican_restaurant": re.compile(r"(?i)\b(mexican|tex\s*mex|taco|burrito|cantina|quesadilla|enchilada)\b"),
    "japanese_restaurant": re.compile(r"(?i)\b(japanese|sushi|ramen|hibachi|teppanyaki|yakitori|tempura)\b"),
    "italian_restaurant": re.compile(r"(?i)\b(italian|pasta|trattoria|osteria|ristorante|pizzeria)\b"),
    "pub": re.compile(r"(?i)\b(pub|bar|gastropub|sports\s*bar|ale\s*house|tavern)\b"),
    "takeaway": re.compile(r"(?i)\b(takeaway|takeout|to\s*go|delivery|pickup|home\s*delivery)\b"),
    "bakery": re.compile(r"(?i)\b(bakery|patisserie|pastry\s*shop|bread|confectionery|cake\s*shop)\b"),
    "food_truck": re.compile(r"(?i)\b(food\s*truck|mobile|street\s*food|cart|vendor)\b"),
    "buffet": re.compile(r"(?i)\b(buffet|all\s*you\s*can\s*eat|self\s*service|smorgasbord|unlimited)\b")
}

HEADER_HINT = re.compile(r"""(?ix)\b
    (
        starters?|appetizers?|snacks?|finger\s*foods?|small\s*plates?|tapas|mezze|antipasti|
        mains?|entrees?|main\s*course|main\s*dishes?|specialit(?:y|ies)|signatures?|
        rice|biryani|pulao|pilaf|fried\s*rice|noodles?|pasta|ramen|udon|pho|
        beverages?|drinks?|juices?|smoothies?|shakes?|lassi|coffee|tea|chai|
        soups?|broths?|bisques?|chowders?|
        salads?|fresh|healthy|greens|
        desserts?|sweets?|ice\s*creams?|cakes?|pastries?|puddings?|
        breads?|rotis?|naans?|parathas?|chapatis?|buns?|rolls?|
        lunch|dinner|breakfast|brunch|
        combo|combos|meals?|sets?|platters?|thalis?|
        tandoori|grilled?|bbq|barbecue|roasted?|
        north\s*indian|south\s*indian|punjabi|gujarati|rajasthani|bengali|
        chinese|indo\s*chinese|thai|japanese|korean|vietnamese|
        italian|mexican|continental|american|mediterranean|
        veg|vegetarian|non\s*veg|chicken|mutton|fish|seafood|
        bakery|pizzas?|burgers?|sandwiches?|wraps?|
        kebabs?|tikkas?|biryanis?|curries?|gravies?|
        fast\s*food|street\s*food|chaat|
        bar|cocktails?|mocktails?|wines?|beers?|spirits?|
        fastfood|appetizer|main|beverage|dessert
    )\b
""")

DISH_PATTERNS = re.compile(r"""(?ix)\b
    (
        chicken|mutton|lamb|beef|pork|fish|prawn|shrimp|crab|
        rice|biryani|pulao|fried\s*rice|noodles|pasta|
        pizza|burger|sandwich|wrap|roll|
        curry|dal|gravy|fry|roast|tikka|kebab|tandoori|
        soup|salad|juice|shake|coffee|tea|
        cake|ice\s*cream|dessert|sweet|
        egg|paneer|cheese|mushroom|vegetable|
        bread|roti|naan|paratha|dosa|idli|vada|
        samosa|pakora|chaat|momos|
        \w+\s+(?:fry|curry|roast|tikka|masala|biryani|rice|noodles)
    )\b
""")

SEP_PATTERNS = [
    re.compile(r"\s+-\s+"),
    re.compile(r"\s+–\s+"),
    re.compile(r"\s+—\s+"),
    re.compile(r"\s+:\s+"),
    re.compile(r"\s+→\s+"),
    re.compile(r"\s*->\s*"),
    re.compile(r"\s+\|\s+"),
    re.compile(r"\s+/\s+(?!.*\d)"),
]

WITH_SPLIT = re.compile(r"(?i)\b(?:with|served\s+with|topped\s+with|accompanied\s+by|comes\s+with)\b")
BULLET_START = re.compile(r"^\s*([•\-\u2022\*\u00B7\u2043\u204B]|[0-9]+[.)]\s*|[a-z][.)]\s*|[ivx]+[.)]\s*)")
COMBO_HEADER = re.compile(r"(?i)\b(lunch|dinner|breakfast|brunch|combo|meal|set|platter|thali|family\s*pack|group\s*meal|sharing|feast)\b")

DESC_LEADS = re.compile(r"""(?ix)^
    (
        with|served\s+with|in|on|over|under|topped\s+with|garnished\s+with|
        and|plus|including|contains|made\s+with|prepared\s+with|
        drizzled|sprinkled|stuffed\s+with|filled\s+with|
        house[- ]made|fresh|home[- ]made|chef[- ]special|
        choice\s+of|served\s+on|comes\s+with|accompanied\s+by
    )\b
""")

DISH_SUFFIXES = re.compile(r"""(?ix)\b
    (
        soup|broth|bisque|chowder|
        fry|fried|deep\s*fried|pan\s*fried|stir\s*fried|
        roast|roasted|grilled?|barbecued?|smoked|
        curry|gravy|masala|dal|daal|
        tikka|kebab|kabab|tandoori|
        manchurian|schezwan|szechuan|hakka|
        kolhapuri|kadai|butter|makhani|
        biryani|pulao|pilaf|fried\s*rice|
        noodles?|pasta|spaghetti|linguine|penne|
        burger|sandwich|wrap|roll|roti|naan|paratha|
        pizza|calzone|quesadilla|taco|burrito|
        salad|bowl|plate|platter|
        shake|smoothie|juice|lassi|
        cake|pastry|pudding|ice\s*cream|
        special|delight|supreme|royale|classic
    )\b
""")

INLINE_SUBHEADER = re.compile(r"^[A-Z0-9\s&./()''\-]{2,30}$")
QUANTITY_PATTERNS = re.compile(r"""(?ix)\b
    (
        \d+\s*(?:pcs?|pieces?|pc|nos?|no|count|
        ml|l|ltr|litre|liter|
        g|gm|gms|gram|grams|kg|kgs|kilogram|
        oz|lb|lbs|pound|pounds|
        bowl|bowls|plate|plates|cup|cups|glass|glasses|
        slice|slices|piece|pieces|stick|sticks|
        serving|servings|portion|portions|
        inch|inches|cm|meter|metre|feet|ft|
        half|quarter|full|double|triple|
        small|medium|large|extra\s*large|jumbo)
    )\b
""")

MENU_ITEM_NUMBERS = re.compile(r"^(?:\d{1,3}[.)]\s*|[a-z][.)]\s*)")
COMMON_ALLERGENS = re.compile(r"(?i)\b(contains?\s+(?:nuts?|dairy|gluten|soy|eggs?|shellfish|fish))\b")

def _txt(x: Union[str, Dict[str, Any]]) -> str:
    return x if isinstance(x, str) else (x.get("text", "") if isinstance(x, dict) else "")

def _x0(x: Union[str, Dict[str, Any]]) -> Optional[float]:
    if isinstance(x, dict):
        if "x0" in x: 
            return float(x["x0"])
        box = x.get("box")
        if isinstance(box, (list, tuple)) and len(box) >= 2:
            return float(box[0])
    return None

def _clean(s: str) -> str:
    s = s.strip()
    s = DOTS.sub(" ", s)
    s = SPACE.sub(" ", s)
    s = s.strip(" ,•-–—:·")
    s = MENU_ITEM_NUMBERS.sub("", s).strip()
    return s

def _is_noise(s: str) -> bool:
    if len(s) < MIN_LINE_LEN:
        return True
    s_lower = s.lower()
    return bool(
        URL_PAT.search(s) or 
        PHONE_PAT.search(s) or 
        PROMO_PAT.search(s_lower) or
        s_lower in {
            "menu", "today's special", "chef's choice", "seasonal", 
            "availability", "subject to", "prices may vary", 
            "tax extra", "service charge", "delivery charges",
            "minimum order", "home delivery", "take away",
            "dine in", "open", "closed", "timing", "hours"
        }
    )

def _uppercase_ratio(s: str) -> float:
    letters = [c for c in s if c.isalpha()]
    if not letters: 
        return 0.0
    return sum(1 for c in letters if c.isupper()) / len(letters)

def _is_inline_subheader(t: str) -> bool:
    t = t.strip()
    if not INLINE_SUBHEADER.match(t) or len(t) > 30:
        return False
    return _uppercase_ratio(t) >= 0.75

def _is_dish_line(t: str) -> bool:
    if len(t) < 3 or len(t) > 150:
        return False
    
    if DISH_PATTERNS.search(t):
        return True
    
    tokens = [w for w in re.split(r"[^\w]+", t) if w and len(w) > 1]
    if not tokens:
        return False
    
    caps_ratio = sum(1 for w in tokens if w[0].isupper()) / len(tokens)
    has_dish_suffix = bool(DISH_SUFFIXES.search(t))
    has_quantity = bool(QUANTITY_PATTERNS.search(t))
    
    return caps_ratio >= 0.3 or has_dish_suffix or (has_quantity and caps_ratio >= 0.2)

def _is_desc_line(t: str) -> bool:
    if len(t) > 200:
        return False
    
    if DESC_LEADS.match(t):
        return True
    
    if t and t[0].islower():
        return True
    
    if t.rstrip().endswith((",", ".", "&")):
        return True
    
    comma_count = t.count(",")
    has_and = " & " in t or " and " in t.lower()
    
    if (comma_count >= 2 or (comma_count >= 1 and has_and)) and not _is_dish_line(t):
        return True
    
    return bool(COMMON_ALLERGENS.search(t))

def _detect_restaurant_type(all_text: str) -> Optional[str]:
    """Detect restaurant type from combined menu text"""
    if not all_text:
        return None
    
    text_lower = all_text.lower()
    
    type_scores = {}
    for rest_type, pattern in RESTAURANT_TYPE_PATTERNS.items():
        matches = len(pattern.findall(text_lower))
        if matches > 0:
            type_scores[rest_type] = matches
    
    if type_scores:
        return max(type_scores.items(), key=lambda x: x[1])[0]
    
    if any(word in text_lower for word in ["pizza", "burger", "fries", "combo"]):
        return "fast_food"
    elif any(word in text_lower for word in ["coffee", "latte", "cappuccino", "espresso"]):
        return "cafe"
    elif any(word in text_lower for word in ["curry", "biryani", "tandoor", "masala"]):
        return "indian_restaurant"
    elif any(word in text_lower for word in ["noodles", "fried rice", "dim sum", "wok"]):
        return "chinese_restaurant"
    else:
        return "casual_dining"

def _extract_restaurant_name(all_text: str) -> Optional[str]:
    """Extract restaurant name from menu text"""
    if not all_text:
        return None
    
    lines = [line.strip() for line in all_text.split('\n') if line.strip()]
    if not lines:
        return None
    
    for line in lines[:5]:
        line_clean = _clean(line)
        if (len(line_clean) > 3 and len(line_clean) < 50 and 
            not PRICE_TOKEN.search(line_clean) and
            not HEADER_HINT.search(line_clean) and
            line_clean.upper() not in {
                "PURE VEG", "VEG ONLY", "NONVEG ONLY", "HALAL", "KOSHER", 
                "ORGANIC", "FRESH", "HOMEMADE", "AUTHENTIC", "TRADITIONAL"
            }):
            return line_clean
    
    return None

def _split_dish_desc(line: str) -> Tuple[str, Optional[str]]:
    t = _clean(line)
    if not t or _is_inline_subheader(t):
        return t, None

    if WITH_SPLIT.search(t):
        parts = WITH_SPLIT.split(t, maxsplit=1)
        if len(parts) == 2:
            lhs, rhs = _clean(parts[0]), _clean(parts[1])
            if rhs and not DISH_SUFFIXES.search(rhs):
                return lhs, f"with {rhs}"

    for pat in SEP_PATTERNS:
        m = pat.search(t)
        if m:
            lhs, rhs = _clean(t[:m.start()]), _clean(t[m.end():])
            if rhs and (DESC_LEADS.match(rhs) or (rhs and rhs[0].islower())):
                return lhs, rhs
            if DISH_SUFFIXES.search(rhs):
                continue
            return t, None
    
    return t, None

def _looks_continuation(prev_x0: Optional[float], cur_x0: Optional[float]) -> bool:
    if prev_x0 is None or cur_x0 is None:
        return False
    return (cur_x0 - prev_x0) > INDENT_THRESHOLD

def _merge_duplicate_sections(sections: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not sections:
        return []
    
    buckets: Dict[str, List[Any]] = {}
    order: List[str] = []
    
    for sec in sections:
        title = _clean(str(sec.get("title", "")))
        key = title.upper()
        if key not in buckets:
            buckets[key] = []
            order.append(key)
        buckets[key].extend(sec.get("lines", []))
    
    result = []
    for key in order:
        if buckets[key]:
            title = key.title() if key else "Menu Items"
            result.append({"title": title, "lines": buckets[key]})
    
    return result

def _title_looks_generic(title: str) -> bool:
    if not title or len(title) > MAX_HEADER_LEN:
        return False
    return bool(NUMERIC_ONLY.match(title) or HEADER_HINT.search(title) or _is_inline_subheader(title))

def _title_looks_dish(title: str) -> bool:
    if not title or len(title) > MAX_TITLE_AS_DISH_LEN:
        return False
    return not _title_looks_generic(title) and _is_dish_line(title)

def _validate_item(dish: str, description: Optional[str]) -> bool:
    if not dish or len(dish) < 2:
        return False
    
    dish_clean = dish.strip()
    if dish_clean.lower() in {
        "item", "dish", "food", "menu", "special", "today",
        "available", "fresh", "hot", "cold", "new"
    }:
        return False
    
    if description and len(description) > 300:
        return False
    
    return True

def parse_menu_sections(
    ocr_sections: List[Dict[str, Any]],
    *,
    merge_duplicate_headers: bool = MERGE_DUP_HEADERS,
    allow_synthetic_item: bool = ALLOW_SYNTH_ITEM
) -> Dict[str, Any]:
    
    if not ocr_sections:
        return {"sections": [], "total_items": 0, "restaurant_name": None, "restaurant_type": None}
    
    all_text = ""
    norm_secs: List[Dict[str, Any]] = []
    
    for sec in ocr_sections:
        title = _clean(str(sec.get("title", "")))
        if DROP_NUMERIC_TITLES and NUMERIC_ONLY.match(title):
            title = ""

        lines_raw = sec.get("lines", [])
        lines: List[Dict[str, Any]] = []
        
        for ln in lines_raw:
            text = _clean(_txt(ln))
            if not text or _is_noise(text):
                continue
            
            all_text += f" {text}"
            entry = {"text": text}
            x0 = _x0(ln)
            if x0 is not None:
                entry["x0"] = float(x0)
            lines.append(entry)

        if title or lines:
            all_text += f" {title}"
            norm_secs.append({"title": title, "lines": lines})

    restaurant_name = _extract_restaurant_name(all_text)
    restaurant_type = _detect_restaurant_type(all_text)

    if merge_duplicate_headers and norm_secs:
        norm_secs = _merge_duplicate_sections(norm_secs)

    out_sections: List[Dict[str, Any]] = []
    total_items = 0

    for sec in norm_secs:
        title = sec["title"]
        lines = sec["lines"]
        items: List[Dict[str, Optional[str]]] = []

        if COMBO_HEADER.search(title):
            desc_parts: List[str] = []
            for ln in lines:
                t = PRICE_TOKEN.sub("", ln["text"]).strip(" ,")
                if t and not _is_inline_subheader(t):
                    cleaned_text = BULLET_START.sub("", t).strip(",")
                    if cleaned_text:
                        desc_parts.append(cleaned_text)
            
            description = ", ".join(desc_parts) if desc_parts else None
            if _validate_item(title, description):
                items.append({"dish": title, "description": description})

        elif _title_looks_dish(title):
            has_desc_lines = any(
                not _is_inline_subheader(ln["text"]) and _is_desc_line(ln["text"]) 
                for ln in lines
            )
            
            if has_desc_lines:
                desc_parts: List[str] = []
                for ln in lines:
                    t = PRICE_TOKEN.sub("", ln["text"]).strip(" ,")
                    if t and not _is_inline_subheader(t):
                        cleaned_text = BULLET_START.sub("", t).strip(",")
                        if cleaned_text:
                            desc_parts.append(cleaned_text)
                
                description = ", ".join(desc_parts) if desc_parts else None
                if _validate_item(title, description):
                    items.append({"dish": title, "description": description})

        else:
            base_x0: Optional[float] = None
            
            for ln in lines:
                t = PRICE_TOKEN.sub("", ln["text"]).strip(" ,")
                if not t:
                    continue

                if _is_inline_subheader(t) and len(t.split()) <= 4:
                    if base_x0 is None and "x0" in ln:
                        base_x0 = float(ln["x0"])
                    continue

                is_cont = _is_desc_line(t)
                cur_x0 = ln.get("x0")
                
                if items and (is_cont or _looks_continuation(base_x0, cur_x0) or BULLET_START.match(t)):
                    prev = items[-1]
                    seg = BULLET_START.sub("", t).strip(" ,")
                    if seg:
                        if prev.get("description"):
                            prev["description"] += ", " + seg
                        else:
                            prev["description"] = seg
                    continue

                dish, desc = _split_dish_desc(t)
                if not dish:
                    continue
                
                if base_x0 is None and cur_x0 is not None:
                    base_x0 = float(cur_x0)

                # More lenient validation
                if len(dish) >= 2 and _validate_item(dish, desc):
                    items.append({"dish": dish, "description": desc})

            # If no items found, try to extract from all lines
            if not items and allow_synthetic_item and lines:
                for ln in lines:
                    t = PRICE_TOKEN.sub("", ln["text"]).strip(" ,")
                    if t and len(t) >= 3 and not _is_noise(t):
                        dish, desc = _split_dish_desc(t)
                        if dish and _validate_item(dish, desc):
                            items.append({"dish": dish, "description": desc})

        if items:
            section_title = title if title else "Menu Items"
            out_sections.append({"title": section_title, "items": items})
            total_items += len(items)

    return {
        "sections": out_sections, 
        "total_items": total_items,
        "restaurant_name": restaurant_name,
        "restaurant_type": restaurant_type
    }

def parse_menu_fast(ocr_sections: List[Dict[str, Any]]) -> Dict[str, Any]:
    return parse_menu_sections(
        ocr_sections,
        merge_duplicate_headers=True,
        allow_synthetic_item=True
    )