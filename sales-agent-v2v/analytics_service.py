from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from datetime import datetime, timedelta
from models import Item, UserAction, UserPreference, Outfit
from typing import Dict, List
from ai_services import GPTService


class AnalyticsService:
    """Service for wardrobe analytics and learning"""
    
    def __init__(self):
        self.gpt_service = GPTService()
    
    def calculate_most_worn_items(self, db: Session, user_id: int) -> List[Dict]:
        """Calculate most-worn items"""
        # Count how many times each item was worn
        worn_actions = db.query(
            UserAction.item_id,
            func.count(UserAction.id).label('wear_count')
        ).filter(
            UserAction.user_id == user_id,
            UserAction.action_type == 'wore_outfit'
        ).group_by(UserAction.item_id).all()
        
        # Get item details
        most_worn = []
        for item_id, wear_count in worn_actions:
            item = db.query(Item).filter(Item.id == item_id).first()
            if item:
                # Calculate days since upload
                days_since_upload = (datetime.now() - item.upload_date).days or 1
                frequency = wear_count / days_since_upload
                
                most_worn.append({
                    "item_id": item.id,
                    "category": item.category,
                    "color": item.color,
                    "wear_count": wear_count,
                    "frequency": round(frequency, 2)
                })
        
        # Sort by frequency
        most_worn.sort(key=lambda x: x['frequency'], reverse=True)
        return most_worn[:10]  # Top 10
    
    def calculate_favorites(self, db: Session, user_id: int) -> List[Dict]:
        """Calculate favorite items based on likes and saves"""
        # Count likes and saves per item
        item_scores = {}
        
        # Get all actions for items
        actions = db.query(UserAction).filter(
            UserAction.user_id == user_id,
            UserAction.item_id.isnot(None),
            UserAction.action_type.in_(['liked', 'saved'])
        ).all()
        
        for action in actions:
            if action.item_id not in item_scores:
                item_scores[action.item_id] = {"likes": 0, "saves": 0}
            
            if action.action_type == 'liked':
                item_scores[action.item_id]["likes"] += 1
            elif action.action_type == 'saved':
                item_scores[action.item_id]["saves"] += 1
        
        # Calculate favorite scores
        favorites = []
        for item_id, scores in item_scores.items():
            item = db.query(Item).filter(Item.id == item_id).first()
            if item:
                favorite_score = (scores["likes"] * 2) + (scores["saves"] * 3)
                favorites.append({
                    "item_id": item.id,
                    "category": item.category,
                    "color": item.color,
                    "favorite_score": favorite_score,
                    "likes": scores["likes"],
                    "saves": scores["saves"]
                })
        
        # Sort by favorite score
        favorites.sort(key=lambda x: x['favorite_score'], reverse=True)
        return favorites[:10]  # Top 10
    
    def find_underutilized_items(self, db: Session, user_id: int, days_threshold: int = 30) -> List[Dict]:
        """Find items that haven't been worn recently"""
        # Get all user items
        items = db.query(Item).filter(Item.user_id == user_id).all()
        
        underutilized = []
        for item in items:
            # Get last worn date
            last_worn = db.query(UserAction).filter(
                UserAction.user_id == user_id,
                UserAction.item_id == item.id,
                UserAction.action_type == 'wore_outfit'
            ).order_by(desc(UserAction.timestamp)).first()
            
            if last_worn:
                days_since_worn = (datetime.now() - last_worn.timestamp).days
            else:
                days_since_worn = (datetime.now() - item.upload_date).days
            
            # Get total wear count
            wear_count = db.query(func.count(UserAction.id)).filter(
                UserAction.user_id == user_id,
                UserAction.item_id == item.id,
                UserAction.action_type == 'wore_outfit'
            ).scalar() or 0
            
            if days_since_worn >= days_threshold or wear_count == 0:
                underutilized.append({
                    "item_id": item.id,
                    "category": item.category,
                    "color": item.color,
                    "days_since_last_worn": days_since_worn,
                    "total_wears": wear_count,
                    "reason": f"Not worn in {days_since_worn} days" if days_since_worn > 0 else "Never worn"
                })
        
        # Sort by days since last worn
        underutilized.sort(key=lambda x: x['days_since_last_worn'], reverse=True)
        return underutilized
    
    def generate_styling_recommendations(self, db: Session, user_id: int, item_id: int) -> List[Dict]:
        """Generate styling recommendations for an underutilized item"""
        item = db.query(Item).filter(Item.id == item_id, Item.user_id == user_id).first()
        if not item:
            return []
        
        # Get user's wardrobe
        wardrobe_items = db.query(Item).filter(Item.user_id == user_id).all()
        
        # Format items for GPT
        wardrobe_data = []
        for w_item in wardrobe_items:
            if w_item.id != item_id:  # Exclude the item itself
                wardrobe_data.append({
                    "category": w_item.category,
                    "color": w_item.color,
                    "material": w_item.material,
                    "formality": w_item.formality,
                    "occasions": w_item.occasions or []
                })
        
        item_data = {
            "category": item.category,
            "color": item.color,
            "material": item.material,
            "formality": item.formality
        }
        
        # Generate recommendations using GPT
        recommendations = self.gpt_service.generate_styling_recommendations(item_data, wardrobe_data)
        return recommendations
    
    def update_user_preferences(self, db: Session, user_id: int):
        """Update user preferences based on actions"""
        # Get all user actions
        actions = db.query(UserAction).filter(
            UserAction.user_id == user_id
        ).all()
        
        if len(actions) < 5:  # Need minimum actions to learn
            return
        
        # Analyze liked/saved outfits
        liked_outfits = []
        rejected_outfits = []
        
        for action in actions:
            if action.outfit_id:
                outfit = db.query(Outfit).filter(Outfit.id == action.outfit_id).first()
                if outfit:
                    outfit_items = [oi.item for oi in outfit.outfit_items]
                    outfit_data = {
                        "items": [{
                            "category": item.category,
                            "color": item.color,
                            "material": item.material,
                            "formality": item.formality,
                            "occasions": item.occasions or []
                        } for item in outfit_items]
                    }
                    
                    if action.action_type in ['liked', 'saved', 'wore_outfit']:
                        liked_outfits.append(outfit_data)
                    elif action.action_type == 'rejected':
                        rejected_outfits.append(outfit_data)
        
        # Extract patterns from liked outfits
        favorite_colors = []
        preferred_styles = []
        favorite_items = []
        
        for outfit in liked_outfits:
            for item in outfit["items"]:
                if item.get("color"):
                    favorite_colors.append(item["color"])
                if item.get("category"):
                    favorite_items.append(item["category"])
                if item.get("formality"):
                    preferred_styles.append(item["formality"])
        
        # Extract patterns from rejected outfits
        disliked_colors = []
        disliked_patterns = []
        
        for outfit in rejected_outfits:
            for item in outfit["items"]:
                if item.get("color"):
                    disliked_colors.append(item["color"])
        
        # Count frequencies
        from collections import Counter
        favorite_colors = [color for color, count in Counter(favorite_colors).most_common(5)]
        favorite_items = [item for item, count in Counter(favorite_items).most_common(5)]
        preferred_styles = [style for style, count in Counter(preferred_styles).most_common(3)]
        disliked_colors = [color for color, count in Counter(disliked_colors).most_common(3)]
        
        # Calculate confidence score
        total_actions = len(actions)
        confidence_score = min(0.95, total_actions / 100.0)  # Max 0.95, increases with actions
        
        # Update or create preferences
        preferences = db.query(UserPreference).filter(UserPreference.user_id == user_id).first()
        if not preferences:
            preferences = UserPreference(user_id=user_id)
            db.add(preferences)
        
        preferences.favorite_colors = favorite_colors
        preferences.preferred_styles = preferred_styles
        preferences.favorite_items = favorite_items
        preferences.disliked_colors = disliked_colors
        preferences.disliked_patterns = disliked_patterns
        preferences.confidence_score = confidence_score
        preferences.total_actions = total_actions
        
        # Update analytics
        preferences.most_worn_items = {str(item["item_id"]): item["wear_count"] 
                                      for item in self.calculate_most_worn_items(db, user_id)}
        preferences.favorite_items = {str(item["item_id"]): item["favorite_score"] 
                                      for item in self.calculate_favorites(db, user_id)}
        
        db.commit()
        return preferences

