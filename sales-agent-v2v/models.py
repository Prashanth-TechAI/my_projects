from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Text, JSON, ForeignKey, ARRAY
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base


class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(100), index=True, nullable=True)  # Optional, no unique constraint
    email = Column(String(255), index=True, nullable=True)  # Optional, no unique constraint
    hashed_password = Column(String(255), nullable=True)  # Optional, no password needed
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    items = relationship("Item", back_populates="owner", cascade="all, delete-orphan")
    outfits = relationship("Outfit", back_populates="user", cascade="all, delete-orphan")
    user_actions = relationship("UserAction", back_populates="user", cascade="all, delete-orphan")
    preferences = relationship("UserPreference", back_populates="user", uselist=False, cascade="all, delete-orphan")


class Item(Base):
    __tablename__ = "items"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Image storage
    image_url = Column(String(500), nullable=False)
    image_path = Column(String(500))  # Local file path
    
    # AI Tags
    category = Column(String(100))  # blazer, pants, shirt, etc.
    color = Column(String(100))  # black, red, blue, etc.
    material = Column(String(100))  # cotton, denim, wool, etc.
    occasions = Column(ARRAY(String))  # ["work", "casual", "party"]
    style_attributes = Column(ARRAY(String))  # ["classic", "professional"]
    formality = Column(String(50))  # formal, casual, semi-formal
    
    # Metadata
    ai_confidence = Column(Float, default=0.0)
    status = Column(String(50), default="processing")  # processing, tagged, error
    upload_date = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    owner = relationship("User", back_populates="items")
    outfit_items = relationship("OutfitItem", back_populates="item", cascade="all, delete-orphan")
    user_actions = relationship("UserAction", back_populates="item", cascade="all, delete-orphan")


class Outfit(Base):
    __tablename__ = "outfits"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Context
    context_type = Column(String(50))  # weather, event, mood, compatibility
    context_data = Column(JSON)  # {"temperature": 15, "condition": "rainy"}
    
    # Outfit details
    reasoning = Column(Text)
    compatibility_score = Column(Float)
    preference_match_score = Column(Float)
    
    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    user = relationship("User", back_populates="outfits")
    outfit_items = relationship("OutfitItem", back_populates="outfit", cascade="all, delete-orphan")
    user_actions = relationship("UserAction", back_populates="outfit", cascade="all, delete-orphan")


class OutfitItem(Base):
    __tablename__ = "outfit_items"
    
    id = Column(Integer, primary_key=True, index=True)
    outfit_id = Column(Integer, ForeignKey("outfits.id"), nullable=False)
    item_id = Column(Integer, ForeignKey("items.id"), nullable=False)
    item_order = Column(Integer, default=0)  # Order in outfit
    
    # Relationships
    outfit = relationship("Outfit", back_populates="outfit_items")
    item = relationship("Item", back_populates="outfit_items")


class UserAction(Base):
    __tablename__ = "user_actions"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    action_type = Column(String(50), nullable=False)  # viewed, liked, saved, rejected, wore_outfit
    outfit_id = Column(Integer, ForeignKey("outfits.id"), nullable=True)
    item_id = Column(Integer, ForeignKey("items.id"), nullable=True)
    
    # Additional data
    reason = Column(String(255), nullable=True)  # Optional user feedback
    action_metadata = Column(JSON)  # Additional action data
    
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    user = relationship("User", back_populates="user_actions")
    outfit = relationship("Outfit", back_populates="user_actions")
    item = relationship("Item", back_populates="user_actions")


class UserPreference(Base):
    __tablename__ = "user_preferences"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    
    # Learned preferences
    favorite_colors = Column(ARRAY(String), default=[])
    preferred_styles = Column(ARRAY(String), default=[])
    favorite_items = Column(ARRAY(String), default=[])  # Item categories
    disliked_colors = Column(ARRAY(String), default=[])
    disliked_patterns = Column(ARRAY(String), default=[])
    disliked_combinations = Column(ARRAY(String), default=[])
    
    # Analytics
    most_worn_items = Column(JSON, default={})  # {item_id: wear_count}
    favorite_items = Column(JSON, default={})  # {item_id: favorite_score}
    underutilized_items = Column(JSON, default={})  # {item_id: days_since_worn}
    
    # Learning metrics
    confidence_score = Column(Float, default=0.0)  # 0.0 to 1.0
    total_actions = Column(Integer, default=0)
    
    # Metadata
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    user = relationship("User", back_populates="preferences")

