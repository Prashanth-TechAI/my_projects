import logging
from fastapi import APIRouter, Form, HTTPException
from fastapi.responses import JSONResponse
from services.company_index import select_company

router = APIRouter()
@router.post("/select", summary="Select a company via name or ID", response_class=JSONResponse)
async def select_company_endpoint(company_identifier: str = Form(..., description="Company ID or Name")):
    try:
        message = select_company(company_identifier)
        return {"message": message}
    except Exception as e:
        logging.exception("Error selecting company")
        raise HTTPException(status_code=500, detail=str(e))