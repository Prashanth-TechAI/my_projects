import os
import re
import cv2
import numpy as np
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse

from TextPreprocess import SmartTextEnhancer
from AWS_Textract import extract_product_label_text, format_product_label_output
from LableParse import run_llm_parse
from AliasBuster import detect_seed_oils

app = FastAPI(title="Label Detection API", version="1.2.0")

def _split_ingredients_list(s: str):
    if not s or not isinstance(s, str):
        return None
    parts = [p.strip(" \t\n\r;") for p in s.split(",")]
    items = [p for p in parts if p]
    return items or None

def safe_llm_parse(ocr_text: str):
    try:
        return run_llm_parse(ocr_text)
    except Exception:
        return {"ingredients_section": None, "nutrition_facts_section": None, "serving_size_section": None}

@app.post("/label-detection")
async def ocr(file: UploadFile = File(...)):
    if file.content_type not in {"image/jpeg", "image/png", "image/tiff", "image/bmp"}:
        raise HTTPException(status_code=400, detail="Upload PNG/JPEG/TIFF/BMP")

    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty file")

    try:
        nparr = np.frombuffer(data, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if img is None:
            raise HTTPException(status_code=400, detail="Invalid image file")

        enhancer = SmartTextEnhancer()
        processed_img = enhancer.enhance_text(img)

        extracted_text = extract_product_label_text(processed_img)
        formatted_text = format_product_label_output(extracted_text) or ""

        sections_found = []
        if formatted_text and "No text detected" not in formatted_text:
            up = formatted_text.upper()
            if 'INGREDIENT' in up:
                sections_found.append("Ingredients List")
            if any(t in up for t in ['NUTRITION', 'PROTEIN', 'VITAMIN', 'CALCIUM']):
                sections_found.append("Nutritional Information")
            if re.search(r'\bcontains?\b', formatted_text, re.I):
                sections_found.append("Allergen Information")
            if re.search(r'\b(serving|portion)\b', formatted_text, re.I):
                sections_found.append("Serving Information")

        parsed = run_llm_parse(formatted_text)

        ingredients_text = (
            parsed.get("ingredients_section")
            or parsed.get("ingredients")
            or ""
        )
        ingredients_list = _split_ingredients_list(ingredients_text)

        raw_hits = detect_seed_oils(formatted_text, ingredients_list)
        seen = set()
        seed_oils = []
        for h in raw_hits:
            name = h.get("canonical")
            if name and name not in seen:
                seed_oils.append({"canonical": name})
                seen.add(name)

        return JSONResponse(content={
            "success": True,
            "extracted_text": formatted_text,
            "sections_detected": sections_found,
            "parsed": parsed,
            "seed_oils": seed_oils
        })

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"OCR processing failed: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
