from __future__ import annotations
from typing import Dict, Any, List, Tuple, Optional
import re
from dataclasses import dataclass
import spacy
from spacy.pipeline import EntityRuler
from NER.Database import seed_oil_database, regulatory_terms
from rapidfuzz import process as rf_process, fuzz
import logging
from groq import Groq
from utils.config import Settings
import json

logger = logging.getLogger("seed_oil_detector")
if not logger.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    logger.addHandler(h)
logger.setLevel(logging.INFO)

NEGATION_RX   = re.compile(r"\b(no|zero|free from|without|not|doesn't contain|does not contain)\b", re.I)
DISCLAIMER_RX = re.compile(r"\b(may contain|processed in|manufactured in a facility|same line|traces of|shared equipment)\b", re.I)
INGR_HDR_RX   = re.compile(r"\bingredients?\b[:\-]?", re.I)
CONTAINS_HDR  = re.compile(r"\bcontains?\b[:\-]?", re.I)
ALLERGEN_RX   = re.compile(r"\b(allergen|allergens|allergy|allergies|warning)\b", re.I)
NUTRITION_RX  = re.compile(r"\b(nutrition|nutritional|facts|information|per serving|calories)\b", re.I)

NON_OIL_INGREDIENTS = {
    'onion', 'onions', 'garlic', 'ginger', 'basil', 'oregano', 'thyme', 'rosemary',
    'salt', 'sugar', 'flour', 'water', 'milk', 'cheese', 'tomato', 'tomatoes',
    'carrot', 'carrots', 'potato', 'potatoes', 'pepper', 'peppers', 'celery',
    'spinach', 'lettuce', 'cucumber', 'corn', 'wheat', 'rice', 'oats', 'barley',
    'chicken', 'beef', 'pork', 'fish', 'salmon', 'tuna', 'egg', 'eggs',
    'vanilla', 'chocolate', 'cocoa', 'lemon', 'lime', 'orange', 'apple',
    'vinegar', 'wine', 'beer', 'yeast', 'baking powder', 'baking soda',
    'juice', 'extract', 'powder', 'paste', 'puree', 'concentrate'
}

@dataclass
class OilHit:
    canonical: str
    matched: str
    where: str
    start: int
    end: int
    confidence: float
    source: str
    category: Optional[str] = None

_OILS = seed_oil_database()
_REGS = regulatory_terms()

def flattenAliases() -> Tuple[List[str], Dict[str, str]]:
    pool, tocanon = [], {}
    for base, meta in _OILS.items():
        all_terms = [base] + meta.get("aliases", [])
        for t in all_terms:
            t2 = t.lower().strip()
            if t2 and t2 not in tocanon:
                pool.append(t2)
                tocanon[t2] = meta["canonical"]
    return pool, tocanon

_ALIAS_POOL, _ALIAS_TO_CANON = flattenAliases()

def buildNlp() -> spacy.Language:
    nlp = spacy.blank("en")
    ruler: EntityRuler = nlp.add_pipe("entity_ruler", config={"phrase_matcher_attr":"LOWER"})
    patterns = []
    for base, meta in _OILS.items():
        canonical = meta["canonical"]
        for phrase in [base] + meta.get("aliases", []):
            phrase_clean = phrase.lower().strip()
            if phrase_clean:
                patterns.append({
                    "label": "SEED_OIL",
                    "pattern": phrase_clean,
                    "id": canonical
                })
    for term, info in _REGS.items():
        category = info.get("category", "unknown")
        patterns.append({
            "label": "REG_OIL",
            "pattern": term.lower(),
            "id": category
        })
        for alias in info.get("aliases", []):
            alias_clean = alias.lower().strip()
            if alias_clean:
                patterns.append({
                    "label": "REG_OIL",
                    "pattern": alias_clean,
                    "id": category
                })
    ruler.add_patterns(patterns)
    return nlp

_NLP = buildNlp()

def sectionSpans(text: str) -> Dict[str, Tuple[int,int]]:
    low = text.lower()
    bounds: Dict[str, Tuple[int,int]] = {}
    ing_m = INGR_HDR_RX.search(low)
    if ing_m:
        start = ing_m.end()
        end = len(text)
        terminators = [
            "contains", "nutrition", "nutritional", "storage", "manufactured",
            "allergen", "serving", "directions", "best before", "expiry",
            "net weight", "distributed by", "made in", "warnings"
        ]
        for cue in terminators:
            i = low.find(cue, start)
            if i != -1:
                end = min(end, i)
        bounds["ingredients"] = (start, end)
    con_m = CONTAINS_HDR.search(low)
    if con_m:
        start = con_m.start()
        end = low.find("\n\n", start)
        if end == -1:
            next_section = min([
                pos for pos in [
                    low.find("nutrition", start + 20),
                    low.find("directions", start + 20),
                    low.find("storage", start + 20)
                ] if pos != -1
            ] + [len(text)])
            end = next_section
        bounds["allergen"] = (start, end)
    nutr_m = NUTRITION_RX.search(low)
    if nutr_m:
        start = nutr_m.start()
        end = low.find("ingredients", start)
        if end == -1:
            end = len(text)
        bounds["nutrition"] = (start, end)
    return bounds

def whereSection(span: Tuple[int,int], sections: Dict[str,Tuple[int,int]]) -> str:
    start, end = span
    for section_name, (sec_start, sec_end) in sections.items():
        if (start >= sec_start and start < sec_end) or (end > sec_start and end <= sec_end):
            return section_name
    return "other"

def calculateConfidence(hit: OilHit, contextWindow: str) -> float:
    base_confidence = hit.confidence
    if hit.where == "ingredients":
        base_confidence = min(1.0, base_confidence * 1.1)
    if hit.source == "regulatory" and hit.where not in ["ingredients", "other"]:
        base_confidence *= 0.8
    supporting_words = [
        "oil", "fat", "shortening", "margarine", "blend", "refined",
        "cold-pressed", "organic", "hydrogenated", "vegetable"
    ]
    context_lower = contextWindow.lower()
    support_count = sum(1 for word in supporting_words if word in context_lower)
    if support_count > 0:
        base_confidence = min(1.0, base_confidence + (support_count * 0.02))
    return base_confidence

def isValidOilMatch(ingredientClean: str, matchedOil: str) -> bool:
    if ingredientClean in NON_OIL_INGREDIENTS:
        return False
    ingredient_words = set(ingredientClean.split())
    oil_words = set(matchedOil.split())
    if len(ingredient_words) == 1 and ingredient_words.issubset(oil_words):
        oil_indicators = {'oil', 'fat', 'shortening', 'margarine', 'butter'}
        if not any(indicator in ingredientClean for indicator in oil_indicators):
            return False
    if len(ingredientClean) < 5:
        return False
    ambiguous_terms = {
        'corn', 'rice', 'coconut', 'palm', 'olive', 'avocado',
        'sesame', 'flax', 'hemp', 'chia', 'pumpkin', 'sunflower'
    }
    if any(term in ingredientClean for term in ambiguous_terms):
        if 'oil' not in ingredientClean and 'fat' not in ingredientClean:
            return False
    return True

def enhancedFuzzyMatching(ingredientClean: str, minScore: float = 95.0) -> Optional[Tuple[str, float]]:
    if ingredientClean in _ALIAS_TO_CANON:
        return (_ALIAS_TO_CANON[ingredientClean], 100.0)
    match_result = rf_process.extractOne(
        ingredientClean,
        _ALIAS_POOL,
        scorer=fuzz.token_set_ratio
    )
    if not match_result or match_result[1] < minScore:
        return None
    matched_alias, score = match_result[0], match_result[1]
    if not isValidOilMatch(ingredientClean, matched_alias):
        return None
    if any(term in ingredientClean for term in ['oil', 'fat', 'shortening', 'margarine']):
        score = min(100.0, score * 1.1)
    len_ratio = min(len(ingredientClean), len(matched_alias)) / max(len(ingredientClean), len(matched_alias))
    if len_ratio < 0.5:
        score *= 0.9
    return (matched_alias, score)

def detectSeedOils(ocrText: str, ingredientsList: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    if not ocrText:
        logger.info("No text to analyze by rules based oil detection system")
        return []
    logger.info("Scanning for seed oils")
    sections = sectionSpans(ocrText)
    hits: Dict[Tuple[str,str,int,int], OilHit] = {}
    doc = _NLP(ocrText)
    for ent in doc.ents:
        if ent.label_ == "SEED_OIL":
            key = ent.text.lower().strip()
            canonical = _ALIAS_TO_CANON.get(key, key.title())
            section = whereSection((ent.start_char, ent.end_char), sections)
            if section == "ingredients":
                confidence = 0.99
            elif section == "allergen":
                confidence = 0.85
            else:
                confidence = 0.80
            hitKey = (canonical, key, ent.start_char, ent.end_char)
            hits[hitKey] = OilHit(
                canonical=canonical,
                matched=ent.text,
                where=section,
                start=ent.start_char,
                end=ent.end_char,
                confidence=confidence,
                source="ruler",
                category="seed_oil"
            )
        elif ent.label_ == "REG_OIL":
            key = ent.text.lower().strip()
            regInfo = None
            
            for term, info in _REGS.items():
                if term == key or key in [a.lower() for a in info.get("aliases", [])]:
                    regInfo = info
                    break
            
            if regInfo:
                if regInfo.get("suppress_output"):
                    continue
                section = whereSection((ent.start_char, ent.end_char), sections)
                category = regInfo.get("category", "unknown")
                confidence = 0.75 if section == "ingredients" else 0.60
                hitKey = (category, key, ent.start_char, ent.end_char)
                hits[hitKey] = OilHit(
                    canonical=(regInfo.get("canonical") or category.replace("_", " ").title()),
                    matched=ent.text,
                    where=section,
                    start=ent.start_char,
                    end=ent.end_char,
                    confidence=confidence,
                    source="regulatory",
                    category=category
                )
    if ingredientsList:
        for ingredient in ingredientsList:
            if not ingredient or len(ingredient.strip()) < 3:
                continue
            ingredientClean = ingredient.lower().strip()
            if ingredientClean in _ALIAS_TO_CANON:
                continue
            matchResult = enhancedFuzzyMatching(ingredientClean)
            if matchResult:
                matchedAlias, score = matchResult
                canonical = _ALIAS_TO_CANON[matchedAlias]
                hitKey = (canonical, ingredientClean, -1, -1)
                hits[hitKey] = OilHit(
                    canonical=canonical,
                    matched=ingredient,
                    where="ingredients",
                    start=-1,
                    end=-1,
                    confidence=score / 100.0,
                    source="fuzzy",
                    category="seed_oil"
                )
    validatedHits: List[OilHit] = []
    for hit in hits.values():
        if hit.start == -1:
            contextWindow = ""
        else:
            windowStart = max(0, hit.start - 100)
            windowEnd = min(len(ocrText), hit.end + 100)
            contextWindow = ocrText[windowStart:windowEnd]
        if NEGATION_RX.search(contextWindow):
            continue
        if DISCLAIMER_RX.search(contextWindow) and hit.where != "ingredients":
            hit.where = "disclaimer"
            hit.confidence = min(hit.confidence, 0.50)
        hit.confidence = calculateConfidence(hit, contextWindow)
        validatedHits.append(hit)
    bestHits: Dict[str, OilHit] = {}
    for hit in validatedHits:
        key = hit.canonical
        if key not in bestHits:
            bestHits[key] = hit
        else:
            currentBest = bestHits[key]
            if hit.where == "ingredients" and currentBest.where != "ingredients":
                bestHits[key] = hit
            elif hit.where == currentBest.where and hit.confidence > currentBest.confidence:
                bestHits[key] = hit
            elif hit.source == "ruler" and currentBest.source == "fuzzy":
                bestHits[key] = hit
    results: List[Dict[str, Any]] = []
    for hit in bestHits.values():
        result = {
            "canonical": hit.canonical,
            "matched": hit.matched,
            "where": hit.where,
            "start": hit.start,
            "end": hit.end,
            "confidence": round(hit.confidence, 3),
            "source": hit.source
        }
        if hit.category and hit.source == "regulatory":
            result["category"] = hit.category
        results.append(result)
    results.sort(key=lambda x: x["confidence"], reverse=True)
    if results:
        logger.info("Rules based oil detection system detected: " + ", ".join(sorted({r["canonical"] for r in results})))
    else:
        logger.info("No seed oils detected by rules based oil detection system")
    return results

def getOilStatistics() -> Dict[str, Any]:
    total_oils = len(_OILS)
    total_aliases = sum(len(meta.get("aliases", [])) + 1 for meta in _OILS.values())
    total_regulatory = len(_REGS)
    total_reg_aliases = sum(len(info.get("aliases", [])) + 1 for info in _REGS.values())
    return {
        "seed_oils_count": total_oils,
        "seed_oil_aliases_count": total_aliases,
        "regulatory_terms_count": total_regulatory,
        "regulatory_aliases_count": total_reg_aliases,
        "total_searchable_terms": total_aliases + total_reg_aliases,
        "fuzzy_matching_available": True
    }


def coerceParsed(parsed: Optional[Dict[str, Any] | List[str] | str]) -> Dict[str, List[str]]:
    if isinstance(parsed, dict):
        ings = parsed.get("INGREDIENTS")
        nuts = parsed.get("NUTRITION_FACTS")
        srvs = parsed.get("SERVING_SIZE")
        return {
            "INGREDIENTS": ings if isinstance(ings, list) else [],
            "NUTRITION_FACTS": nuts if isinstance(nuts, list) else [],
            "SERVING_SIZE": srvs if isinstance(srvs, list) else [],
        }
    if isinstance(parsed, list):
        return {"INGREDIENTS": [str(x).strip() for x in parsed if str(x).strip()], "NUTRITION_FACTS": [], "SERVING_SIZE": []}
    if isinstance(parsed, str) and parsed.strip():
        parts = [p.strip() for p in parsed.split(",") if p.strip()]
        return {"INGREDIENTS": parts, "NUTRITION_FACTS": [], "SERVING_SIZE": []}
    return {"INGREDIENTS": [], "NUTRITION_FACTS": [], "SERVING_SIZE": []}

def detectSeedOilsLlmGlobal(parsed: Dict[str, List[str]], ocrText: Optional[str] = None, extraContext: Optional[str] = None) -> List[str]:
    safeParsed = coerceParsed(parsed)
    settings = Settings()
    if not settings.GROQ_API_KEY:
        logger.info("LLM Oil inference system key missing")
        return []
    ing = "\n".join(safeParsed.get("INGREDIENTS", []) or [])
    nut = "\n".join(safeParsed.get("NUTRITION_FACTS", []) or [])
    srv = "\n".join(safeParsed.get("SERVING_SIZE", []) or [])
    raw = ocrText or ""
    ctx = f"\nEXTRA CONTEXT:\n{extraContext}\n" if extraContext else ""
    text = f"INGREDIENTS:\n{ing}\n\nNUTRITION:\n{nut}\n\nSERVING:\n{srv}\n\nRAW:\n{raw}\n"
    prompt = f"""You identify seed oils mentioned in food label text using your global knowledge.

CONTRACT:
Return a JSON with exactly this shape:
{{"seed_oils": []}}

RULES:
- List only seed oils that are explicitly present in the text.
- Use widely recognized names (e.g., Sunflower Oil, Canola Oil, Palm Oil, Soybean Oil, Corn Oil, Safflower Oil, Cottonseed Oil, Grapeseed Oil, Rice Bran Oil, Sesame Oil, Peanut Oil, Mustard Seed Oil).
- If the text says generic terms like "vegetable oil" or "edible vegetable oil", return "Vegetable Oil".
- If the text says blends like "blended edible vegetable oil" or "oil blend", return "Vegetable Oil Blend".
- Do not infer oils that are not clearly mentioned.
- No explanations, only the JSON.

TEXT:
{ctx}
{text}
Return only the JSON."""
    client = Groq(api_key=settings.GROQ_API_KEY)
    resp = client.chat.completions.create(
        model=settings.GROQ_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.0,
        response_format={"type": "json_object"},
        max_tokens=256,
    )
    content = (resp.choices[0].message.content or "").strip()
    try:
        data = json.loads(content)
    except Exception:
        return []
    oils = data.get("seed_oils") or []
    out, seen = [], set()
    for name in oils:
        n = str(name).strip()
        if n and n not in seen:
            out.append(n)
            seen.add(n)
    if out:
        logger.info("LLM Oil inference system detected: " + ", ".join(out))
    else:
        logger.info("No seed oils detected by LLM Oil inference system")
    return out

def detectSeedOilsHybrid(ocrText: str, parsed: Optional[Dict[str, Any] | List[str] | str] = None, extraContext: Optional[str] = None) -> List[Dict[str, Any]]:
    safeParsed = coerceParsed(parsed)
    ingredientsList = safeParsed["INGREDIENTS"] or None
    primary: List[Dict[str, Any]] = []
    try:
        primary = detectSeedOils(ocrText, ingredientsList)
    except Exception:
        primary = []
    if primary:
        names = ", ".join(sorted({h["canonical"] for h in primary if h.get("canonical")}))
        logger.info("Rules based oil detection system detected: " + names if names else "Rules based oil detection system detected")
        return primary
    llmNames: List[str] = []
    try:
        llmNames = detectSeedOilsLlmGlobal(safeParsed, ocrText, extraContext)
    except Exception:
        llmNames = []
    if not llmNames:
        logger.info("No seed oils detected by LLM Oil inference system")
        return []
    results: List[Dict[str, Any]] = []
    for name in sorted(set(llmNames)):
        results.append({
            "canonical": name,
            "matched": name,
            "where": "llm",
            "start": -1,
            "end": -1,
            "confidence": 0.7,
            "source": "llm"
        })
    logger.info("LLM Oil inference system detected: " + ", ".join([r["canonical"] for r in results]))
    return results