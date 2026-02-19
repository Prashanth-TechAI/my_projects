from typing import Any, Dict, List, Optional
from groq import Groq
import os, json, re, logging, time, random
from dotenv import load_dotenv
from pydantic import ValidationError
from models_labels.model import LLMResponse
from utils.config import Settings
from utils.ratelimiter import groq_api_call
import httpx

settings = Settings()

def setupLogger():
    logger = logging.getLogger("food_label_parser")
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter('%(asctime)s | %(levelname)s | %(message)s')
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    return logger

logger = setupLogger()

def groqClient() -> Groq:
    load_dotenv()
    key = settings.GROQ_API_KEY
    if not key:
        logger.error("AI service key is missing")
        raise RuntimeError("GROQ_API_KEY is missing")
    return Groq(api_key=key)

def extractFirstJson(text: str) -> Optional[str]:
    text = text.lstrip("\ufeff").strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", text)
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()
    start = None
    depth = 0
    in_string = False
    escaped = False
    for i, char in enumerate(text):
        if start is None:
            if char == '{':
                start = i
                depth = 1
                in_string = False
                escaped = False
        else:
            if in_string:
                if escaped:
                    escaped = False
                elif char == '\\':
                    escaped = True
                elif char == '"':
                    in_string = False
            else:
                if char == '"':
                    in_string = True
                elif char == '{':
                    depth += 1
                elif char == '}':
                    depth -= 1
                    if depth == 0:
                        return text[start:i+1]
    return None

def normalizeWhitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()

def filterAndOrderResults(ocr_text: str, parsed_result: Dict[str, List[str]]) -> Dict[str, List[str]]:
    def clean(items: List[str]) -> List[str]:
        out = []
        seen = set()
        for s in items or []:
            s2 = s.strip()
            if s2 and s2 not in seen:
                out.append(s2)
                seen.add(s2)
        return out
    return {
        "INGREDIENTS": clean(parsed_result.get("INGREDIENTS", [])),
        "NUTRITION_FACTS": clean(parsed_result.get("NUTRITION_FACTS", [])),
        "SERVING_SIZE": clean(parsed_result.get("SERVING_SIZE", [])),
    }

@groq_api_call
def makeGroqRequest(client: Groq, prompt: str):
    return client.chat.completions.create(
        model=settings.GROQ_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.0,
        response_format={"type": "json_object"},
        max_tokens=1200,
    )

def groqRequestWithRetry(client: Groq, prompt: str) -> str:
    max_attempts = 3
    base_delay = 0.5
    for attempt in range(max_attempts):
        try:
            logger.info("Reading label with AI")
            response = makeGroqRequest(client, prompt)
            content = (response.choices[0].message.content or "").strip()
            logger.info("AI read completed")
            return content
        except (httpx.TimeoutException, httpx.HTTPError):
            delay = base_delay * (2 ** attempt) + random.uniform(0, 0.2)
            logger.warning(f"AI request retrying in {delay:.2f}s")
            if attempt < max_attempts - 1:
                time.sleep(delay)
        except Exception:
            delay = base_delay * (2 ** attempt) + random.uniform(0, 0.2)
            logger.warning(f"AI request retrying in {delay:.2f}s")
            if attempt < max_attempts - 1:
                time.sleep(delay)
    logger.error("AI request failed after retries")
    raise RuntimeError("AI parsing failed after retries")

def callLlmParser(client: Groq, ocr_text: str) -> str:
    prompt = f"""
You read food label text and return clean structured data with dropping nothing

Return ONLY one JSON object with exactly:
{{
  "INGREDIENTS": [],
  "NUTRITION_FACTS": [],
  "SERVING_SIZE": []
}}

Rules:
- Use the RAW OCR text to understand and FIX obvious spelling errors.
- Do not skip any text, drop nothing
- Keep label content only.
- INGREDIENTS: If an "Ingredients:" section exists, split into one item per ingredient; keep parentheses.
- NUTRITION_FACTS: One fact per item, e.g., "Calories 60", "Sodium 890mg", "% Daily Value 3%".
- SERVING_SIZE: One detail per item, e.g., "About 2 servings per container", "Serving size 1 cup (227g)".
- Preserve information; do not drop meaningful items.
- Do not skip any text, drop nothing
- If a category truly does not exist, return an empty list.
- No text other than the JSON object.

RAW OCR TEXT:
---
{ocr_text}
---
Return ONLY the JSON object.
"""
    return groqRequestWithRetry(client, prompt)

def findSectionSpan(text: str, header_pattern: re.Pattern, next_headers: List[re.Pattern]) -> Optional[tuple]:
    match = header_pattern.search(text)
    if not match:
        return None
    start = match.start()
    end = len(text)
    for pattern in next_headers:
        next_match = pattern.search(text, match.end())
        if next_match:
            end = min(end, next_match.start())
    return (start, end)

def splitIngredientsText(segment: str) -> List[str]:
    if ":" in segment:
        segment = segment.split(":", 1)[1]
    segment = segment.strip()
    ingredients = []
    current = []
    depth = 0
    for char in segment:
        if char == "(":
            depth += 1
            current.append(char)
        elif char == ")":
            depth = max(0, depth - 1)
            current.append(char)
        elif char in [",", ";"] and depth == 0:
            item = "".join(current).strip()
            if item:
                ingredients.append(item)
            current = []
        else:
            current.append(char)
    final_item = "".join(current).strip()
    if final_item:
        ingredients.append(final_item)
    return ingredients

def extractIngredientsRuleBased(text: str, span: Optional[tuple]) -> List[str]:
    if not span:
        return []
    start, end = span
    segment = text[start:end]
    return splitIngredientsText(segment)

def extractNutritionFactsRuleBased(text: str, span: Optional[tuple]) -> List[str]:
    if not span:
        return []
    start, end = span
    segment = text[start:end]
    lines = [line.strip() for line in segment.split("\n")]
    nutrition_facts = []
    nutrition_pattern = re.compile(
        r"\d|\b(kcal|calories?|protein|carb|fat|sodium|fiber|sugar|vitamin|calcium|iron|potassium|%|g|mg|mcg|iu)\b",
        re.IGNORECASE
    )
    for line in lines:
        if line and nutrition_pattern.search(line):
            nutrition_facts.append(line)
    seen = set()
    deduped = []
    for fact in nutrition_facts:
        if fact not in seen:
            deduped.append(fact)
            seen.add(fact)
    return deduped

def extractServingSizeRuleBased(text: str, span: Optional[tuple]) -> List[str]:
    lines = []
    if span:
        start, end = span
        segment = text[start:end]
        lines = [line.strip() for line in segment.split("\n")]
    else:
        lines = [line.strip() for line in text.split("\n")]
    serving_info = []
    serving_pattern = re.compile(r"\bserv(ing|ings)\b|\bper\s+container\b|\bserv\s*size\b", re.IGNORECASE)
    for line in lines:
        if line and serving_pattern.search(line):
            serving_info.append(line)
    seen = set()
    deduped = []
    for info in serving_info:
        if info not in seen:
            deduped.append(info)
            seen.add(info)
    return deduped

def ruleBasedParsing(ocr_text: str) -> Dict[str, List[str]]:
    if not ocr_text:
        return {"INGREDIENTS": [], "NUTRITION_FACTS": [], "SERVING_SIZE": []}
    logger.info("Rule based reading")
    ingredients_pattern = re.compile(r"\bingredients?\b[:\-]?", re.IGNORECASE)
    nutrition_pattern = re.compile(r"\bnutrition(al)?(\s+facts)?\b|\bfacts\b", re.IGNORECASE)
    serving_pattern = re.compile(r"\bserv(ing|ings)\b", re.IGNORECASE)
    ingredients_span = findSectionSpan(ocr_text, ingredients_pattern, [nutrition_pattern, serving_pattern])
    nutrition_span = findSectionSpan(ocr_text, nutrition_pattern, [ingredients_pattern, serving_pattern])
    serving_span = findSectionSpan(ocr_text, serving_pattern, [ingredients_pattern, nutrition_pattern])
    result = {
        "INGREDIENTS": extractIngredientsRuleBased(ocr_text, ingredients_span),
        "NUTRITION_FACTS": extractNutritionFactsRuleBased(ocr_text, nutrition_span),
        "SERVING_SIZE": extractServingSizeRuleBased(ocr_text, serving_span),
    }
    cleaned = filterAndOrderResults(ocr_text, result)
    ic, nc, sc = len(cleaned["INGREDIENTS"]), len(cleaned["NUTRITION_FACTS"]), len(cleaned["SERVING_SIZE"])
    logger.info(f"Rule based reading done: ingredients={ic}, nutrition={nc}, serving={sc}")
    return cleaned

def rawTextFallback(ocr_text: str) -> Dict[str, List[str]]:
    logger.info("Using simple text list")
    lines = [line.strip() for line in ocr_text.split("\n") if line.strip()]
    return {
        "INGREDIENTS": lines,
        "NUTRITION_FACTS": lines,
        "SERVING_SIZE": lines,
    }

def parseFoodLabel(ocr_text: str) -> Dict[str, List[str]]:
    if not ocr_text or not ocr_text.strip():
        logger.warning("No text to read")
        return LLMResponse(INGREDIENTS=[], NUTRITION_FACTS=[], SERVING_SIZE=[]).dict()
    logger.info("Reading label")
    try:
        start_time = time.time()
        client = groqClient()
        raw_response = callLlmParser(client, ocr_text)
        llm_duration = time.time() - start_time
        logger.info(f"AI reading completed in {llm_duration:.2f}s")
        json_content = extractFirstJson(raw_response)
        if not json_content:
            logger.warning("AI result unclear, using backup")
            return _tryFallbackMethods(ocr_text)
        try:
            parsed_data = json.loads(json_content)
        except json.JSONDecodeError:
            logger.warning("AI result not valid JSON, using backup")
            return _tryFallbackMethods(ocr_text)
        try:
            validated = LLMResponse.parse_obj(parsed_data)
        except ValidationError:
            logger.warning("AI result not in expected format, using backup")
            return _tryFallbackMethods(ocr_text)
        final_result = filterAndOrderResults(ocr_text, validated.dict())
        if sum(len(v) for v in final_result.values()) == 0:
            logger.warning("Nothing useful found, using backup")
            return _tryFallbackMethods(ocr_text)
        ic, nc, sc = len(final_result["INGREDIENTS"]), len(final_result["NUTRITION_FACTS"]), len(final_result["SERVING_SIZE"])
        logger.info(f"Reading successful: ingredients={ic}, nutrition={nc}, serving={sc}")
        return LLMResponse.parse_obj(final_result).dict()
    except Exception:
        logger.error("Could not read with AI, using backup")
        return _tryFallbackMethods(ocr_text)

def _tryFallbackMethods(ocr_text: str) -> Dict[str, List[str]]:
    rule_based_result = ruleBasedParsing(ocr_text)
    if any(rule_based_result.values()):
        return LLMResponse.parse_obj(rule_based_result).dict()
    logger.warning("Falling back to simple text")
    raw_result = rawTextFallback(ocr_text)
    return LLMResponse.parse_obj(raw_result).dict()