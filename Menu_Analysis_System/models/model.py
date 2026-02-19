from pydantic import BaseModel, Field, validator
from typing import Dict, List, Optional, Any
from datetime import datetime

class FileUploadValidation(BaseModel):
    
    filename: str = Field(..., description="Original filename")
    content_type: Optional[str] = Field(None, description="File content type")
    size_bytes: int = Field(..., ge=0, description="File size in bytes")
    
    @validator('filename')
    def validate_filename(cls, v):
        if not v:
            raise ValueError("Filename required")
        
        valid_extensions = {'.jpg', '.jpeg', '.png', '.pdf', '.webp', '.bmp', '.tiff'}
        if not any(v.lower().endswith(ext) for ext in valid_extensions):
            raise ValueError(f"Invalid file type. Allowed: {', '.join(valid_extensions)}")
        return v
    
    @validator('size_bytes')
    def validate_file_size(cls, v):
        max_size = 10 * 1024 * 1024
        if v > max_size:
            raise ValueError("File too large (max 10MB)")
        if v == 0:
            raise ValueError("Empty file not allowed")
        return v

class OilAnalysis(BaseModel):
    predicted_oils: Dict[str, float]

class MenuItem(BaseModel):
    dish: str
    description: Optional[str]
    cookingmethod: str
    cuisinetype: str
    oil_analysis: OilAnalysis

class MenuSection(BaseModel):
    title: str
    items: List[MenuItem]

class MenuAnalysisResponse(BaseModel):
    restaurant_type: str
    sections: List[MenuSection]
    
    @validator('sections')
    def validate_sections_structure(cls, v):
        if not isinstance(v, list):
            raise ValueError("Sections must be a list")
        if len(v) == 0:
            raise ValueError("At least one section required")
        return v

class ErrorResponse(BaseModel):
    success: bool = False
    message: str
    error_code: str
    timestamp: datetime = Field(default_factory=datetime.now)
    error_details: Optional[Dict[str, Any]] = None