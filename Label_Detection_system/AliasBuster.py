from __future__ import annotations
from typing import Dict, Any, List, Tuple, Optional
import re
from dataclasses import dataclass
import spacy
from spacy.pipeline import EntityRuler
from Database import seed_oil_database, regulatory_terms
from rapidfuzz import process as rf_process, fuzz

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

def _flatten_aliases() -> Tuple[List[str], Dict[str, str]]:
    pool, tocanon = [], {}
    for base, meta in _OILS.items():
        all_terms = [base] + meta.get("aliases", [])
        for t in all_terms:
            t2 = t.lower().strip()
            if t2 and t2 not in tocanon:
                pool.append(t2)
                tocanon[t2] = meta["canonical"]
    return pool, tocanon

_ALIAS_POOL, _ALIAS_TO_CANON = _flatten_aliases()

def _build_nlp() -> spacy.Language:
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

_NLP = _build_nlp()

def _section_spans(text: str) -> Dict[str, Tuple[int,int]]:
    low = text.lower()
    bounds = {}
    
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

def _where(span: Tuple[int,int], sections: Dict[str,Tuple[int,int]]) -> str:
    start, end = span
    
    for section_name, (sec_start, sec_end) in sections.items():
        if (start >= sec_start and start < sec_end) or (end > sec_start and end <= sec_end):
            return section_name
    
    return "other"

def _calculate_confidence(hit: OilHit, context_window: str) -> float:
    base_confidence = hit.confidence
    
    if hit.where == "ingredients":
        base_confidence = min(1.0, base_confidence * 1.1)
    
    if hit.source == "regulatory" and hit.where not in ["ingredients", "other"]:
        base_confidence *= 0.8
    
    supporting_words = [
        "oil", "fat", "shortening", "margarine", "blend", "refined",
        "cold-pressed", "organic", "hydrogenated", "vegetable"
    ]
    
    context_lower = context_window.lower()
    support_count = sum(1 for word in supporting_words if word in context_lower)
    
    if support_count > 0:
        base_confidence = min(1.0, base_confidence + (support_count * 0.02))
    
    return base_confidence

def _is_valid_oil_match(ingredient_clean: str, matched_oil: str) -> bool:

    if ingredient_clean in NON_OIL_INGREDIENTS:
        return False

    ingredient_words = set(ingredient_clean.split())
    oil_words = set(matched_oil.split())

    if len(ingredient_words) == 1 and ingredient_words.issubset(oil_words):
        oil_indicators = {'oil', 'fat', 'shortening', 'margarine', 'butter'}
        if not any(indicator in ingredient_clean for indicator in oil_indicators):
            return False

    if len(ingredient_clean) < 5:
        return False
    
    ambiguous_terms = {
        'corn', 'rice', 'coconut', 'palm', 'olive', 'avocado', 
        'sesame', 'flax', 'hemp', 'chia', 'pumpkin', 'sunflower'
    }
    
    if any(term in ingredient_clean for term in ambiguous_terms):
        if 'oil' not in ingredient_clean and 'fat' not in ingredient_clean:
            return False
    
    return True

def _enhanced_fuzzy_matching(ingredient_clean: str, min_score: float = 95.0) -> Optional[Tuple[str, float]]:

    if ingredient_clean in _ALIAS_TO_CANON:
        return (_ALIAS_TO_CANON[ingredient_clean], 100.0)
    
    match_result = rf_process.extractOne(
        ingredient_clean, 
        _ALIAS_POOL, 
        scorer=fuzz.token_set_ratio
    )
    
    if not match_result or match_result[1] < min_score:
        return None
    
    matched_alias, score = match_result[0], match_result[1]
    
    if not _is_valid_oil_match(ingredient_clean, matched_alias):
        return None

    if any(term in ingredient_clean for term in ['oil', 'fat', 'shortening', 'margarine']):
        score = min(100.0, score * 1.1)
    
    len_ratio = min(len(ingredient_clean), len(matched_alias)) / max(len(ingredient_clean), len(matched_alias))
    if len_ratio < 0.5:
        score *= 0.9
    
    return (matched_alias, score)

def detect_seed_oils(ocr_text: str, ingredients_list: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    if not ocr_text: 
        return []
    
    sections = _section_spans(ocr_text)
    hits: Dict[Tuple[str,str,int,int], OilHit] = {}

    doc = _NLP(ocr_text)
    for ent in doc.ents:
        if ent.label_ == "SEED_OIL":
            key = ent.text.lower().strip()
            canonical = _ALIAS_TO_CANON.get(key, key.title())
            section = _where((ent.start_char, ent.end_char), sections)
            
            if section == "ingredients":
                confidence = 0.99
            elif section == "allergen":
                confidence = 0.85
            else:
                confidence = 0.80
            
            hit_key = (canonical, key, ent.start_char, ent.end_char)
            hits[hit_key] = OilHit(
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
            reg_info = None
            
            for term, info in _REGS.items():
                if term == key or key in [a.lower() for a in info.get("aliases", [])]:
                    reg_info = info
                    break
            
            if reg_info:
                section = _where((ent.start_char, ent.end_char), sections)
                category = reg_info.get("category", "unknown")
                
                confidence = 0.75 if section == "ingredients" else 0.60
                
                hit_key = (category, key, ent.start_char, ent.end_char)
                hits[hit_key] = OilHit(
                    canonical=category.replace("_", " ").title(),
                    matched=ent.text,
                    where=section,
                    start=ent.start_char,
                    end=ent.end_char,
                    confidence=confidence,
                    source="regulatory",
                    category=category
                )

    if ingredients_list:
        for ingredient in ingredients_list:
            if not ingredient or len(ingredient.strip()) < 3:
                continue
                
            ingredient_clean = ingredient.lower().strip()
            
            if ingredient_clean in _ALIAS_TO_CANON:
                continue
            
            match_result = _enhanced_fuzzy_matching(ingredient_clean)
            
            if match_result:
                matched_alias, score = match_result
                canonical = _ALIAS_TO_CANON[matched_alias]
                
                hit_key = (canonical, ingredient_clean, -1, -1)
                hits[hit_key] = OilHit(
                    canonical=canonical,
                    matched=ingredient,
                    where="ingredients",
                    start=-1,
                    end=-1,
                    confidence=score / 100.0,
                    source="fuzzy",
                    category="seed_oil"
                )

    validated_hits: List[OilHit] = []
    
    for hit in hits.values():
        if hit.start == -1:
            context_window = ""
        else:
            window_start = max(0, hit.start - 100)
            window_end = min(len(ocr_text), hit.end + 100)
            context_window = ocr_text[window_start:window_end]
        
        if NEGATION_RX.search(context_window):
            continue
        
        if DISCLAIMER_RX.search(context_window) and hit.where != "ingredients":
            hit.where = "disclaimer"
            hit.confidence = min(hit.confidence, 0.50)
        
        hit.confidence = _calculate_confidence(hit, context_window)
        
        validated_hits.append(hit)

    best_hits: Dict[str, OilHit] = {}
    
    for hit in validated_hits:
        key = hit.canonical
        
        if key not in best_hits:
            best_hits[key] = hit
        else:
            current_best = best_hits[key]
            
            if hit.where == "ingredients" and current_best.where != "ingredients":
                best_hits[key] = hit
            elif hit.where == current_best.where and hit.confidence > current_best.confidence:
                best_hits[key] = hit
            elif hit.source == "ruler" and current_best.source == "fuzzy":
                best_hits[key] = hit

    results = []
    for hit in best_hits.values():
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
    
    return results

def get_oil_statistics() -> Dict[str, Any]:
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