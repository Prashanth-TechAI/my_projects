from __future__ import annotations

import re
from typing import List, Optional
from pydantic import BaseModel, validator


class LLMRequest(BaseModel):
    ocr_text: str


class LLMResponse(BaseModel):
    INGREDIENTS: List[str] = []
    NUTRITION_FACTS: List[str] = []
    SERVING_SIZE: List[str] = []

    @validator("INGREDIENTS", "NUTRITION_FACTS", "SERVING_SIZE", pre=True)
    def _coerce_list(cls, v):
        if v is None:
            return []
        if isinstance(v, list):
            return [str(x).strip() for x in v if str(x).strip()]
        if isinstance(v, str):
            parts = [p.strip() for p in re.split(r"\n|[;]|,(?=\s*\S)", v) if p.strip()]
            return parts
        return []

    @validator("INGREDIENTS", "NUTRITION_FACTS", "SERVING_SIZE")
    def _dedupe_preserve_order(cls, v: List[str]) -> List[str]:
        seen, out = set(), []
        for item in v:
            if item not in seen:
                out.append(item)
                seen.add(item)
        return out

class APIResponse(BaseModel):
    seed_oils: List[str]