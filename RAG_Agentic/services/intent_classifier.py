# services/intent_classifier.py
import tensorflow as tf
import numpy as np
import pickle
import logging
import os
from utils.config import settings

try:
    print("DEBUG: loading model from", settings.INTENT_MODEL_PATH)
    
    # Check if it's a SavedModel format (has saved_model.pb)
    model_path = settings.INTENT_MODEL_PATH
    saved_model_path = os.path.join(model_path, "saved_model.pb")
    
    if os.path.exists(saved_model_path):
        print("DEBUG: Loading SavedModel format")
        # Load as SavedModel
        model = tf.saved_model.load(model_path)
        # Get the inference function
        infer_func = model.signatures["serving_default"]
        print("DEBUG: SavedModel loaded successfully")
    else:
        print("DEBUG: Loading Keras model format")
        # Try to load as Keras model
        model = tf.keras.models.load_model(model_path, compile=False)
        print("DEBUG: Keras model loaded successfully")
    
    # Load label encoder and vocab
    with open(settings.LABEL_ENCODER_PATH, "rb") as f:
        label_encoder = pickle.load(f)
    with open(settings.VOCAB_PATH, "rb") as f:
        vocab = pickle.load(f)
    
    # Set up vectorizer if it's a Keras model
    if hasattr(model, 'get_layer'):
        vectorizer = model.get_layer("text_vectorization")
        vectorizer.set_vocabulary(vocab)
    
    logging.info("Intent classifier loaded successfully.")
    
except Exception as e:
    logging.exception("Error loading intent classifier")
    model = None
    label_encoder = None
    vocab = None

def predict_intent(query: str) -> str:
    if model is None or label_encoder is None:
        raise ValueError("Intent classifier not properly loaded.")
    
    try:
        # Handle SavedModel format
        if hasattr(model, 'signatures'):
            # For SavedModel format
            infer_func = model.signatures["serving_default"]
            query_tensor = tf.constant([query], dtype=tf.string)
            result = infer_func(query_tensor)
            preds = result['intent'].numpy()
        else:
            # For Keras model format
            query_tensor = tf.constant([query], dtype=tf.string)
            preds = model.predict(query_tensor)
        
        pred_index = np.argmax(preds, axis=1)
        return label_encoder.inverse_transform(pred_index)[0]
        
    except Exception as e:
        logging.error(f"Error predicting intent: {e}")
        # Fallback to simple rule-based classification
        query_lower = query.lower()
        analytical_keywords = [
            "how many", "count", "total", "sum", "average", "revenue", 
            "sales", "profit", "budget", "amount", "percentage", "rate",
            "statistics", "analytics", "report", "dashboard", "calculate"
        ]
        
        if any(keyword in query_lower for keyword in analytical_keywords):
            return "analytical"
        else:
            return "semantic"