from typing import Any, Dict, List, Optional
from groq import Groq
import os, json, re, logging, time
from dotenv import load_dotenv
from pydantic import ValidationError
from model import LLMResponse

logger = logging.getLogger()
if not logger.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(name)s %(message)s'))
    logger.addHandler(h)
logger.setLevel(logging.INFO)


def _client() -> Groq:
    load_dotenv()
    key = os.getenv("GROQ_API_KEY")
    if not key:
        logger.error("GROQ_API_KEY missing")
        raise RuntimeError("GROQ_API_KEY environment variable is missing")
    return Groq(api_key=key)


def _extract_first_json(s: str) -> Optional[str]:
    s = s.lstrip("\ufeff").strip()
    if s.startswith("```"):
        s = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", s)
        if s.endswith("```"):
            s = s[:-3]
        s = s.strip()
    start = None
    depth = 0
    in_str = False
    esc = False
    for i, ch in enumerate(s):
        if start is None:
            if ch == '{':
                start = i; depth = 1; in_str = False; esc = False
        else:
            if in_str:
                if esc:
                    esc = False
                elif ch == '\\':
                    esc = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch == '{':
                    depth += 1
                elif ch == '}':
                    depth -= 1
                    if depth == 0:
                        return s[start:i+1]
    return None


def _normalize_spaces(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _filter_verbatim_and_order(ocr_text: str, result: Dict[str, List[str]]) -> Dict[str, List[str]]:
    ocr_norm = _normalize_spaces(ocr_text)

    def keep(items: List[str]) -> List[str]:
        kept = []
        positions = []
        for it in items:
            it_norm = _normalize_spaces(it)
            idx = ocr_norm.find(it_norm)
            if idx != -1:
                kept.append(it)
                positions.append(idx)
        if not kept:
            return []
        order = [x for _, x in sorted(zip(positions, kept), key=lambda t: t[0])]
        seen, deduped = set(), []
        for x in order:
            if x not in seen:
                deduped.append(x); seen.add(x)
        return deduped

    return {
        "INGREDIENTS": keep(result.get("INGREDIENTS", [])),
        "NUTRITION_FACTS": keep(result.get("NUTRITION_FACTS", [])),
        "SERVING_SIZE": keep(result.get("SERVING_SIZE", [])),
    }


def _call_llm(client: Groq, text: str) -> str:
    prompt = f"""
You are a STRICT food label parser.

CONTRACT:
Return ONLY one JSON object (no code fences, no prose) with EXACTLY these keys as arrays of strings:
{{
  "INGREDIENTS": [],
  "NUTRITION_FACTS": [],
  "SERVING_SIZE": []
}}

RULES:
- Every list item must be an EXACT, VERBATIM substring copied from OCR TEXT.
- Do NOT infer, normalize, or re-calculate numbers/units.
- Do NOT add or delete items; if unclear, copy the exact substring.
- Preserve the original order.
- INGREDIENTS: If an "Ingredients:" section exists, split into one item per ingredient (keep parentheses).
- NUTRITION_FACTS: One fact per item (e.g., "Calories 60", "Sodium 890mg", "% Daily Value 3%").
- SERVING_SIZE: One detail per item (e.g., "about 2 servings per container", "Serving size 1 cup (227g)").
- If a category truly does not exist, return an empty list for that category.
- No keys other than the three above.

OCR TEXT:
---
{text}
---
Return ONLY the JSON object.
""".strip()

    resp = client.chat.completions.create(
        model="compound-beta-mini",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.0,
        response_format={"type": "json_object"},
        max_tokens=1200,
    )
    return (resp.choices[0].message.content or "").strip()


def run_llm_parse(ocr_text: str) -> Dict[str, List[str]]:

    req_id = f"req-{int(time.time()*1000)}"
    if not ocr_text or not ocr_text.strip():
        logger.info("%s input_empty", req_id)
        return {"INGREDIENTS": [], "NUTRITION_FACTS": [], "SERVING_SIZE": []}

    t0 = time.time()
    client = _client()
    raw = _call_llm(client, ocr_text)
    logger.info("%s llm_ok bytes=%d ms=%d", req_id, len(raw), round((time.time()-t0)*1000))

    json_str = _extract_first_json(raw)
    if not json_str:
        logger.error("%s parse_fail no_json_block", req_id)
        return {"INGREDIENTS": [], "NUTRITION_FACTS": [], "SERVING_SIZE": []}

    try:
        data = json.loads(json_str)
    except Exception as e:
        logger.error("%s json_fail err=%s", req_id, str(e))
        return {"INGREDIENTS": [], "NUTRITION_FACTS": [], "SERVING_SIZE": []}

    try:
        model = LLMResponse.parse_obj(data)
    except ValidationError as ve:
        logger.error("%s pydantic_fail err=%s", req_id, ve)
        return {"INGREDIENTS": [], "NUTRITION_FACTS": [], "SERVING_SIZE": []}

    arrays: Dict[str, List[str]] = model.dict()

    filtered = _filter_verbatim_and_order(ocr_text, arrays)

    logger.info(
        "%s done sizes ingr=%d nutr=%d serving=%d",
        req_id,
        len(filtered["INGREDIENTS"]),
        len(filtered["NUTRITION_FACTS"]),
        len(filtered["SERVING_SIZE"]),
    )
    return filtered
