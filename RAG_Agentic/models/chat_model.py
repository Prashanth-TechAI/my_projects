from pydantic import BaseModel, Field
from typing import Optional, List

class ChatRequest(BaseModel):
    query: str = Field(..., description="User's query")
    session_id: Optional[str] = Field(None, description="Optional session identifier")

class ChatResponse(BaseModel):
    response: str = Field(..., description="LLM-generated response")
    next_questions: List[str] = Field(default_factory=list, description="Follow-up questions")
    pipeline: str = Field(..., description="Which pipeline was used: 'semantic' or 'analytical'")

