from fastapi import FastAPI, UploadFile, File, HTTPException, Depends, Form
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel
from datetime import datetime
import os

from database import get_db, init_db
from models import User, Item, Outfit, OutfitItem, UserAction, UserPreference
from ai_services import GeminiVisionService, GPTService
from image_service import ImageService
from analytics_service import AnalyticsService
from config import settings

# Initialize FastAPI app
app = FastAPI(title="FitChk MVP API", version="1.0.0")

# Mount static files for image serving
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

# Initialize services
gemini_service = GeminiVisionService()
gpt_service = GPTService()
image_service = ImageService()
analytics_service = AnalyticsService()

# Initialize database on startup
@app.on_event("startup")
async def startup_event():
    init_db()
    print("Database initialized")


# Pydantic models for requests/responses
class UserCreate(BaseModel):
    username: Optional[str] = None  # Optional, can create user with just ID


class ItemResponse(BaseModel):
    id: int
    user_id: int
    image_url: str
    category: Optional[str]
    color: Optional[str]
    material: Optional[str]
    occasions: Optional[List[str]]
    style_attributes: Optional[List[str]]
    formality: Optional[str]
    ai_confidence: float
    status: str
    
    class Config:
        from_attributes = True


class OutfitRequest(BaseModel):
    context_type: str  # weather, event, mood, general
    context_data: dict  # {"temperature": 15, "condition": "rainy"} or {"event": "interview"} or {"mood": "confident"}


class OutfitResponse(BaseModel):
    id: int
    user_id: int
    context_type: str
    context_data: dict
    reasoning: Optional[str]
    compatibility_score: Optional[float]
    items: List[ItemResponse]
    
    class Config:
        from_attributes = True


class UserActionRequest(BaseModel):
    action_type: str  # viewed, liked, saved, rejected, wore_outfit
    outfit_id: Optional[int] = None
    item_id: Optional[int] = None
    reason: Optional[str] = None


# API Routes

@app.get("/")
async def root():
    return {"message": "FitChk MVP API", "status": "running"}


@app.post("/api/users/{user_id}/create")
async def create_user(user_id: int, username: Optional[str] = None, db: Session = Depends(get_db)):
    """Create a new user (no authentication required)"""
    # Check if user already exists
    existing_user = db.query(User).filter(User.id == user_id).first()
    if existing_user:
        return {"user_id": existing_user.id, "username": existing_user.username, "message": "User already exists"}
    
    # Create user with minimal info
    new_user = User(
        id=user_id,
        username=username or f"user_{user_id}",
        email=f"user_{user_id}@fitchk.local",  # Dummy email
        hashed_password=""  # No password needed
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    # Create default preferences
    preferences = UserPreference(user_id=new_user.id)
    db.add(preferences)
    db.commit()
    
    return {"user_id": new_user.id, "username": new_user.username, "message": "User created successfully"}


def get_or_create_user(user_id: int, db: Session) -> User:
    """Helper function to get user or create if doesn't exist"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        # Auto-create user if doesn't exist
        user = User(
            id=user_id,
            username=f"user_{user_id}",
            email=f"user_{user_id}@fitchk.local",
            hashed_password=""
        )
        db.add(user)
        # Create default preferences
        preferences = UserPreference(user_id=user_id)
        db.add(preferences)
        db.commit()
        db.refresh(user)
    return user


@app.post("/api/users/{user_id}/items/upload")
async def upload_item(
    user_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """Upload clothing item from camera/gallery"""
    # Get or create user automatically
    user = get_or_create_user(user_id, db)
    
    try:
        # Save image
        image_path, image_url = await image_service.save_uploaded_file(file, user_id)
        
        # Create item record
        item = Item(
            user_id=user_id,
            image_url=image_url,
            image_path=image_path,
            status="processing"
        )
        db.add(item)
        db.commit()
        db.refresh(item)
        
        # Process image with AI (async in background)
        try:
            # Analyze with Gemini
            vision_tags = gemini_service.analyze_image(image_path)
            
            # Classify occasion with GPT
            occasion_tags = gpt_service.classify_occasion(
                category=vision_tags.get("category", ""),
                color=vision_tags.get("color", ""),
                material=vision_tags.get("material", ""),
                style=", ".join(vision_tags.get("style_attributes", []))
            )
            
            # Update item with tags
            item.category = vision_tags.get("category")
            item.color = vision_tags.get("color")
            item.material = vision_tags.get("material")
            item.style_attributes = vision_tags.get("style_attributes", [])
            item.occasions = occasion_tags.get("occasions", [])
            item.formality = occasion_tags.get("formality", "casual")
            item.ai_confidence = vision_tags.get("ai_confidence", 0.0)
            item.status = "tagged"
            
            db.commit()
            db.refresh(item)
            
        except Exception as e:
            print(f"AI processing error: {str(e)}")
            item.status = "error"
            db.commit()
        
        return ItemResponse.from_orm(item)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@app.post("/api/users/{user_id}/items/upload-url")
async def upload_item_from_url(
    user_id: int,
    url: str = Form(...),
    db: Session = Depends(get_db)
):
    """Upload clothing item from URL"""
    # Get or create user automatically
    user = get_or_create_user(user_id, db)
    
    try:
        # Download image
        image_path, image_url = await image_service.download_from_url(url, user_id)
        
        # Create item record
        item = Item(
            user_id=user_id,
            image_url=image_url,
            image_path=image_path,
            status="processing"
        )
        db.add(item)
        db.commit()
        db.refresh(item)
        
        # Process image with AI
        try:
            # Analyze with Gemini
            vision_tags = gemini_service.analyze_image(image_path)
            
            # Classify occasion with GPT
            occasion_tags = gpt_service.classify_occasion(
                category=vision_tags.get("category", ""),
                color=vision_tags.get("color", ""),
                material=vision_tags.get("material", ""),
                style=", ".join(vision_tags.get("style_attributes", []))
            )
            
            # Update item with tags
            item.category = vision_tags.get("category")
            item.color = vision_tags.get("color")
            item.material = vision_tags.get("material")
            item.style_attributes = vision_tags.get("style_attributes", [])
            item.occasions = occasion_tags.get("occasions", [])
            item.formality = occasion_tags.get("formality", "casual")
            item.ai_confidence = vision_tags.get("ai_confidence", 0.0)
            item.status = "tagged"
            
            db.commit()
            db.refresh(item)
            
        except Exception as e:
            print(f"AI processing error: {str(e)}")
            item.status = "error"
            db.commit()
        
        return ItemResponse.from_orm(item)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"URL upload failed: {str(e)}")


@app.get("/api/users/{user_id}/items")
async def get_user_items(user_id: int, db: Session = Depends(get_db)):
    """Get all items for a user"""
    items = db.query(Item).filter(Item.user_id == user_id).all()
    return [ItemResponse.from_orm(item) for item in items]


@app.post("/api/users/{user_id}/outfits/generate")
async def generate_outfit(
    user_id: int,
    request: OutfitRequest,
    db: Session = Depends(get_db)
):
    """Generate outfit based on context"""
    # Get or create user automatically
    user = get_or_create_user(user_id, db)
    
    # Get user's wardrobe
    items = db.query(Item).filter(
        Item.user_id == user_id,
        Item.status == "tagged"
    ).all()
    
    if len(items) < 2:
        raise HTTPException(status_code=400, detail="Need at least 2 items in wardrobe")
    
    # Format items for GPT
    wardrobe_data = []
    for item in items:
        wardrobe_data.append({
            "id": item.id,
            "category": item.category or "item",
            "color": item.color or "unknown",
            "material": item.material or "",
            "formality": item.formality or "casual",
            "occasions": item.occasions or []
        })
    
    # Generate outfit using GPT
    context = {
        "type": request.context_type,
        "data": request.context_data
    }
    
    generation_result = gpt_service.generate_outfit(wardrobe_data, context)
    
    # Match suggested categories to actual items
    suggested_categories = generation_result.get("suggested_categories", [])
    selected_items = []
    
    # Simple matching: find items matching suggested categories
    for category in suggested_categories:
        category_lower = category.lower()
        for item in items:
            if item.category and category_lower in item.category.lower():
                if item.id not in [i.id for i in selected_items]:
                    selected_items.append(item)
                    break
    
    # If not enough items matched, add more
    if len(selected_items) < 2:
        for item in items:
            if item.id not in [i.id for i in selected_items]:
                selected_items.append(item)
                if len(selected_items) >= 4:  # Max 4 items per outfit
                    break
    
    # Create outfit record
    outfit = Outfit(
        user_id=user_id,
        context_type=request.context_type,
        context_data=request.context_data,
        reasoning=generation_result.get("reasoning", ""),
        compatibility_score=generation_result.get("compatibility_score", 0.0)
    )
    db.add(outfit)
    db.commit()
    db.refresh(outfit)
    
    # Add items to outfit
    for idx, item in enumerate(selected_items):
        outfit_item = OutfitItem(
            outfit_id=outfit.id,
            item_id=item.id,
            item_order=idx
        )
        db.add(outfit_item)
    
    db.commit()
    db.refresh(outfit)
    
    # Get outfit items
    outfit_items = [oi.item for oi in outfit.outfit_items]
    
    return {
        "outfit_id": outfit.id,
        "context_type": outfit.context_type,
        "context_data": outfit.context_data,
        "reasoning": outfit.reasoning,
        "compatibility_score": outfit.compatibility_score,
        "items": [ItemResponse.from_orm(item) for item in outfit_items]
    }


@app.post("/api/users/{user_id}/actions")
async def record_action(
    user_id: int,
    action: UserActionRequest,
    db: Session = Depends(get_db)
):
    """Record user action (like, save, reject, etc.)"""
    # Get or create user automatically
    user = get_or_create_user(user_id, db)
    
    # Create action
    user_action = UserAction(
        user_id=user_id,
        action_type=action.action_type,
        outfit_id=action.outfit_id,
        item_id=action.item_id,
        reason=action.reason
    )
    db.add(user_action)
    db.commit()
    db.refresh(user_action)
    
    # Update preferences if enough actions
    if action.action_type in ['liked', 'saved', 'rejected', 'wore_outfit']:
        analytics_service.update_user_preferences(db, user_id)
    
    return {"action_id": user_action.id, "message": "Action recorded"}


@app.get("/api/users/{user_id}/analytics")
async def get_analytics(user_id: int, db: Session = Depends(get_db)):
    """Get wardrobe analytics"""
    # Get or create user automatically
    user = get_or_create_user(user_id, db)
    
    # Calculate analytics
    most_worn = analytics_service.calculate_most_worn_items(db, user_id)
    favorites = analytics_service.calculate_favorites(db, user_id)
    underutilized = analytics_service.find_underutilized_items(db, user_id)
    
    # Get preferences
    preferences = db.query(UserPreference).filter(UserPreference.user_id == user_id).first()
    
    return {
        "most_worn_items": most_worn,
        "favorite_items": favorites,
        "underutilized_items": underutilized,
        "preferences": {
            "favorite_colors": preferences.favorite_colors if preferences else [],
            "preferred_styles": preferences.preferred_styles if preferences else [],
            "confidence_score": preferences.confidence_score if preferences else 0.0
        }
    }


@app.get("/api/users/{user_id}/items/{item_id}/styling")
async def get_styling_recommendations(
    user_id: int,
    item_id: int,
    db: Session = Depends(get_db)
):
    """Get styling recommendations for an item"""
    # Get or create user automatically
    user = get_or_create_user(user_id, db)
    # Verify item belongs to user
    item = db.query(Item).filter(Item.id == item_id, Item.user_id == user_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    
    recommendations = analytics_service.generate_styling_recommendations(db, user_id, item_id)
    
    return {
        "item_id": item_id,
        "recommendations": recommendations
    }


@app.get("/api/users/{user_id}/outfits")
async def get_user_outfits(user_id: int, db: Session = Depends(get_db)):
    """Get all outfits for a user"""
    outfits = db.query(Outfit).filter(Outfit.user_id == user_id).order_by(Outfit.created_at.desc()).all()
    
    result = []
    for outfit in outfits:
        outfit_items = [oi.item for oi in outfit.outfit_items]
        result.append({
            "outfit_id": outfit.id,
            "context_type": outfit.context_type,
            "context_data": outfit.context_data,
            "reasoning": outfit.reasoning,
            "compatibility_score": outfit.compatibility_score,
            "items": [ItemResponse.from_orm(item) for item in outfit_items],
            "created_at": outfit.created_at.isoformat()
        })
    
    return result


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

