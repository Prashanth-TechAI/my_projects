import logging
from fastapi import APIRouter, Form, HTTPException
from fastapi.responses import JSONResponse
from services.intent_classifier import predict_intent
from services.llm_service import LLMService
from services.analysis_service import AnalysisService
from models.chat_model import ChatResponse

router = APIRouter()
@router.post("/query", summary="Process user query", response_class=JSONResponse, response_model=ChatResponse)
async def query_endpoint(query: str = Form(..., description="User query string")):

    try:
        intent = predict_intent(query)
        logging.info(f"[CHAT] Predicted intent='{intent}' for query='{query}'")

        if intent.lower() == "analytical":
            analysis_service = AnalysisService()
            answer, followups = analysis_service.get_response(query)
            pipeline_used = "analytical"
        else:
            llm_service = LLMService()
            answer, followups = llm_service.get_response(query, conversation_history="")
            pipeline_used = "semantic"

        return ChatResponse(
            response=answer,
            next_questions=followups,
            pipeline=pipeline_used
        )
    except Exception as e:
        import traceback
        traceback.print_exc()
        logging.exception("Error processing query")
        raise HTTPException(status_code=500, detail=str(e))
