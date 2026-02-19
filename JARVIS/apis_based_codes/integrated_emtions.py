#!/usr/bin/env python3
# detection_module.py
# Modular detection system for JARVIS UI integration

import os
import time
import cv2
import numpy as np
import torch
from collections import Counter, deque
from ultralytics import YOLO
from tensorflow.keras.models import Sequential, load_model
from tensorflow.keras.layers import Conv2D, MaxPooling2D, Dropout, Flatten, Dense

os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'  # quiet TF logs

class DetectionSystem:
    """Integrated object and emotion detection system"""
    
    EMOTIONS = {0: "Angry", 1: "Disgusted", 2: "Fearful", 3: "Happy", 4: "Neutral", 5: "Sad", 6: "Surprised"}
    INPUT_SIZE = (48, 48)
    
    def __init__(self, yolo_model="yolov8n.pt", emotion_model="model.h5", avg_interval=10.0):
        self.yolo_model_path = yolo_model
        self.emotion_model_path = emotion_model
        self.avg_interval = avg_interval
        
        # Detection state
        self.last_obj_print = 0.0
        self.last_det_counts = Counter()
        self.last_det_frame = None
        self.frame_idx = 0
        self.det_every = 2  # Run YOLO every N frames
        
        # Emotion state
        self.emo_window = deque()
        self.last_emo_print = time.time()
        
        # Models
        self.yolo = None
        self.emotion_model = None
        self.face_cascade = None
        self.device = self._pick_device()
        
        self._initialize_models()
    
    def _pick_device(self):
        """Select best available device"""
        if torch.cuda.is_available():
            return "cuda"
        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            return "mps"
        return "cpu"
    
    def _build_emotion_model(self):
        """Build emotion detection model architecture"""
        m = Sequential()
        m.add(Conv2D(32, kernel_size=(3, 3), activation='relu', input_shape=(48, 48, 1)))
        m.add(Conv2D(64, kernel_size=(3, 3), activation='relu'))
        m.add(MaxPooling2D(pool_size=(2, 2)))
        m.add(Dropout(0.25))

        m.add(Conv2D(128, kernel_size=(3, 3), activation='relu'))
        m.add(MaxPooling2D(pool_size=(2, 2)))
        m.add(Conv2D(128, kernel_size=(3, 3), activation='relu'))
        m.add(MaxPooling2D(pool_size=(2, 2)))
        m.add(Dropout(0.25))

        m.add(Flatten())
        m.add(Dense(1024, activation='relu'))
        m.add(Dropout(0.5))
        m.add(Dense(7, activation='softmax'))
        return m
    
    def _load_emotion_model(self):
        """Load emotion detection model"""
        try:
            m = self._build_emotion_model()
            m.load_weights(self.emotion_model_path)
            return m
        except Exception:
            return load_model(self.emotion_model_path)
    
    def _initialize_models(self):
        """Initialize all detection models"""
        try:
            # Load YOLO
            print(f"[DetectionSystem] Loading YOLO model: {self.yolo_model_path}")
            self.yolo = YOLO(self.yolo_model_path)
            
            # Load emotion model
            print(f"[DetectionSystem] Loading emotion model: {self.emotion_model_path}")
            self.emotion_model = self._load_emotion_model()
            
            # Load face cascade
            cascade_path = "haarcascade_frontalface_default.xml"
            if not os.path.exists(cascade_path):
                cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
            
            self.face_cascade = cv2.CascadeClassifier(cascade_path)
            if self.face_cascade.empty():
                raise Exception(f"Could not load face cascade")
            
            print(f"[DetectionSystem] Models loaded successfully on device: {self.device}")
            
        except Exception as e:
            print(f"[DetectionSystem] Error loading models: {e}")
            raise
    
    def _preprocess_face(self, gray_roi):
        """Preprocess face ROI for emotion detection"""
        x = cv2.resize(gray_roi, self.INPUT_SIZE).astype("float32") / 255.0
        x = np.expand_dims(x, -1)   # (48,48,1)
        x = np.expand_dims(x, 0)    # (1,48,48,1)
        return x
    
    def process_frame(self, frame):
        """
        Process a single frame for both object and emotion detection
        Returns: annotated_frame, detection_info
        """
        self.frame_idx += 1
        detection_info = {
            'objects': {},
            'emotions': {},
            'faces_detected': 0
        }
        
        # --- Object Detection ---
        det_frame = self.last_det_frame if self.last_det_frame is not None else frame.copy()
        
        if self.frame_idx % max(1, self.det_every) == 0:
            try:
                results = self.yolo.predict(
                    source=frame, 
                    imgsz=640, 
                    conf=0.25,
                    device=self.device, 
                    verbose=False
                )
                res = results[0]  # Results object
                det_frame = res.plot()  # Draw detections
                self.last_det_frame = det_frame
                
                # Collect object counts
                if res.boxes is not None:
                    names = res.names
                    cls = res.boxes.cls.tolist()
                    obj_names = [names[int(c)] for c in cls]
                    self.last_det_counts = Counter(obj_names)
                    detection_info['objects'] = dict(self.last_det_counts)
                
            except Exception as e:
                print(f"[DetectionSystem] YOLO error: {e}")
                det_frame = frame.copy()
        
        # --- Emotion Detection ---
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(gray, scaleFactor=1.3, minNeighbors=5)
        
        # Use det_frame as base for final output
        out_frame = det_frame.copy()
        per_frame_probs = []
        
        detection_info['faces_detected'] = len(faces)
        
        for (x, y, w, h) in faces:
            # Draw face rectangle
            cv2.rectangle(out_frame, (x, y - 50), (x + w, y + h + 10), (255, 0, 0), 2)
            
            # Extract and process face
            roi = gray[y:y+h, x:x+w]
            try:
                xin = self._preprocess_face(roi)
                probs = self.emotion_model.predict(xin, verbose=0)[0]  # (7,)
                per_frame_probs.append(probs)
                
                # Draw emotion label
                emotion_label = self.EMOTIONS[int(np.argmax(probs))]
                confidence = float(np.max(probs)) * 100
                label_text = f"{emotion_label} ({confidence:.0f}%)"
                
                self._draw_text(out_frame, label_text, (x + 10, max(25, y - 10)), scale=0.7)
                
            except Exception as e:
                print(f"[DetectionSystem] Emotion detection error: {e}")
        
        # Update rolling emotion window
        now = time.time()
        if per_frame_probs:
            self.emo_window.append((now, np.mean(per_frame_probs, axis=0)))
        
        # Drop old entries
        while self.emo_window and self.emo_window[0][0] < now - self.avg_interval:
            self.emo_window.popleft()
        
        # Compute rolling average emotions
        if self.emo_window:
            stacked = np.stack([p for (_, p) in self.emo_window], axis=0)
            avg_probs = stacked.mean(axis=0)
            top_idx = int(np.argmax(avg_probs))
            top_pct = float(avg_probs[top_idx]) * 100.0
            
            # Get top 3 emotions
            top3 = avg_probs.argsort()[-3:][::-1]
            
            detection_info['emotions'] = {
                'primary': {
                    'emotion': self.EMOTIONS[top_idx],
                    'confidence': top_pct
                },
                'top3': [(self.EMOTIONS[i], float(avg_probs[i]) * 100) for i in top3],
                'full_breakdown': {self.EMOTIONS[i]: float(avg_probs[i]) * 100 for i in range(7)}
            }
            
            # Draw rolling average on frame
            avg_text = f"Avg {int(self.avg_interval)}s: {self.EMOTIONS[top_idx]} ({top_pct:.1f}%)"
            self._draw_text(out_frame, avg_text, (10, 30), scale=0.8, color=(0, 255, 255))
            
            # Draw top 3 breakdown
            breakdown = " / ".join(f"{self.EMOTIONS[i]} {avg_probs[i]*100:.0f}%" for i in top3)
            self._draw_text(out_frame, breakdown, (10, 60), scale=0.6, color=(200, 200, 255))
        
        return out_frame, detection_info
    
    def _draw_text(self, img, text, org, scale=0.8, color=(255,255,255), thick=2):
        """Draw text with outline for better visibility"""
        cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (0,0,0), thick+2, cv2.LINE_AA)
        cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, color, thick, cv2.LINE_AA)
    
    def get_current_detections(self):
        """Get current detection summary"""
        info = {
            'objects': dict(self.last_det_counts) if self.last_det_counts else {},
            'emotions': {}
        }
        
        if self.emo_window:
            stacked = np.stack([p for (_, p) in self.emo_window], axis=0)
            avg_probs = stacked.mean(axis=0)
            top_idx = int(np.argmax(avg_probs))
            info['emotions'] = {
                'primary': self.EMOTIONS[top_idx],
                'confidence': float(avg_probs[top_idx]) * 100
            }
        
        return info
    
    def cleanup(self):
        """Cleanup resources"""
        print("[DetectionSystem] Cleaning up resources...")