#!/usr/bin/env python3
# enhanced_ui.py
# Enhanced JARVIS UI with integrated object and emotion detection

import pygame
import cv2
import requests
import numpy as np
from datetime import datetime
import sys
import math
import time
from integrated_emtions import DetectionSystem

# Import our detection module
try:
    from integrated_emtions import DetectionSystem
    DETECTION_AVAILABLE = True
    print("[UI] Detection system imported successfully")
except ImportError as e:
    print(f"[UI] Warning: Detection system not available: {e}")
    DETECTION_AVAILABLE = False

pygame.init()

WIDTH, HEIGHT = 1366, 768
FPS = 60
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
CYAN = (0, 255, 255)
LIGHT_BLUE = (100, 200, 255)
DARK_BLUE = (10, 30, 60)
ACCENT_BLUE = (64, 224, 255)
GLASS_BLUE = (20, 50, 100, 180)
BORDER_BLUE = (100, 200, 255, 200)
GREEN = (0, 255, 0)
ORANGE = (255, 165, 0)
RED = (255, 0, 0)

class DigitalFont:
    """Custom digital-style font renderer"""
    def __init__(self):
        self.segment_width = 2
        self.segment_length = 12
        
    def draw_digit(self, surface, digit, x, y, size=1.0):
        """Draw a single digit in 7-segment display style"""
        w = int(self.segment_length * size)
        h = int(self.segment_width * size)
        
        patterns = {
            '0': [1,1,1,1,1,1,0], '1': [0,1,1,0,0,0,0], '2': [1,1,0,1,1,0,1],
            '3': [1,1,1,1,0,0,1], '4': [0,1,1,0,0,1,1], '5': [1,0,1,1,0,1,1],
            '6': [1,0,1,1,1,1,1], '7': [1,1,1,0,0,0,0], '8': [1,1,1,1,1,1,1],
            '9': [1,1,1,1,0,1,1], ':': [0,0,0,0,0,0,0], ' ': [0,0,0,0,0,0,0]
        }
        
        if digit not in patterns:
            return x + w + 5
            
        pattern = patterns[digit]
        
        if pattern[0]:
            pygame.draw.rect(surface, CYAN, (x+2, y, w-4, h))
        if pattern[1]:
            pygame.draw.rect(surface, CYAN, (x+w-h, y+2, h, w//2-2))
        if pattern[2]:
            pygame.draw.rect(surface, CYAN, (x+w-h, y+w//2, h, w//2-2))
        if pattern[3]:
            pygame.draw.rect(surface, CYAN, (x+2, y+w-h, w-4, h))
        if pattern[4]:
            pygame.draw.rect(surface, CYAN, (x, y+w//2, h, w//2-2))
        if pattern[5]:
            pygame.draw.rect(surface, CYAN, (x, y+2, h, w//2-2))
        if pattern[6]:
            pygame.draw.rect(surface, CYAN, (x+2, y+w//2-h//2, w-4, h))
            
        if digit == ':':
            dot_size = int(3 * size)
            pygame.draw.circle(surface, CYAN, (x + w//2, y + w//3), dot_size)
            pygame.draw.circle(surface, CYAN, (x + w//2, y + 2*w//3), dot_size)
            
        return x + w + int(5 * size)

class ProfessionalWidget:
    def __init__(self, x, y, width, height, title):
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.title = title
        self.animation_time = 0
        self.glow_alpha = 0
        self.hover_animation = 0
        
    def update(self, dt):
        """Update animations"""
        self.animation_time += dt
        self.glow_alpha = (math.sin(self.animation_time * 2) + 1) * 30 + 50
        
    def draw_background(self, screen):
        bg_surface = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        pygame.draw.rect(bg_surface, GLASS_BLUE, (0, 0, self.width, self.height))
        border_color = (*BORDER_BLUE[:3], int(self.glow_alpha))
        pygame.draw.rect(bg_surface, border_color, (0, 0, self.width, self.height), 1)
        pygame.draw.line(bg_surface, (255, 255, 255, 50), (2, 2), (self.width-2, 2))
        pygame.draw.line(bg_surface, (255, 255, 255, 50), (2, 2), (2, self.height-2))
        corner_size = 8
        pygame.draw.lines(bg_surface, ACCENT_BLUE, False, [(0, corner_size), (0, 0), (corner_size, 0)], 2)
        pygame.draw.lines(bg_surface, ACCENT_BLUE, False, [(self.width-corner_size, 0), (self.width, 0), (self.width, corner_size)], 2)
        
        screen.blit(bg_surface, (self.x, self.y))

class VideoBackground:
    def __init__(self, video_path):
        self.video_path = video_path
        self.cap = None
        self.load_video()
        
    def load_video(self):
        try:
            self.cap = cv2.VideoCapture(self.video_path)
            print("[VideoBackground] Video loaded successfully")
        except Exception as e:
            print(f"[VideoBackground] Error loading video: {e}")
            self.cap = None
            
    def get_frame(self):
        if self.cap is None:
            return None
            
        ret, frame = self.cap.read()
        if not ret:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ret, frame = self.cap.read()
            
        if ret:
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            frame = cv2.resize(frame, (WIDTH, HEIGHT))
            frame = pygame.surfarray.make_surface(frame.swapaxes(0, 1))
            return frame
        return None

class EnhancedCamera:
    def __init__(self):
        self.cap = None
        self.detection_system = None
        self.last_detection_info = {}
        self.init_camera()
        self.init_detection()
        
    def init_camera(self):
        try:
            self.cap = cv2.VideoCapture(0)  # Use default camera
            if not self.cap.isOpened():
                print("[EnhancedCamera] Warning: Camera not available")
                self.cap = None
            else:
                print("[EnhancedCamera] Camera initialized successfully")
        except Exception as e:
            print(f"[EnhancedCamera] Error initializing camera: {e}")
            self.cap = None
    
    def init_detection(self):
        """Initialize detection system if available"""
        if DETECTION_AVAILABLE:
            try:
                self.detection_system = DetectionSystem()
                print("[EnhancedCamera] Detection system initialized")
            except Exception as e:
                print(f"[EnhancedCamera] Error initializing detection: {e}")
                self.detection_system = None
        else:
            print("[EnhancedCamera] Detection system not available")
            
    def get_frame(self, width, height):
        if self.cap is None:
            return None, {}
            
        ret, frame = self.cap.read()
        if not ret:
            return None, {}
        
        # Flip frame horizontally for mirror effect
        frame = cv2.flip(frame, 1)
        
        # Process with detection system if available
        detection_info = {}
        if self.detection_system is not None:
            try:
                frame, detection_info = self.detection_system.process_frame(frame)
                self.last_detection_info = detection_info
            except Exception as e:
                print(f"[EnhancedCamera] Detection processing error: {e}")
                detection_info = self.last_detection_info
        
        # Convert to pygame surface
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame_resized = cv2.resize(frame_rgb, (width, height))
        pygame_frame = pygame.surfarray.make_surface(frame_resized.swapaxes(0, 1))
        
        return pygame_frame, detection_info
        
    def release(self):
        if self.cap:
            self.cap.release()
        if self.detection_system:
            self.detection_system.cleanup()

def get_weather_data():
    """Get real-time weather data"""
    try:
        api_key = "2607b85b48a5da32c890d28d34a2eb67"
        city = "Jaipur"
        url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={api_key}&units=metric"
        
        response = requests.get(url, timeout=5)
        data = response.json()
        
        weather_main = data['weather'][0]['main'].lower()
        
        weather_status = {
            'clear': 'CLEAR',
            'clouds': 'CLOUDY', 
            'rain': 'RAINY',
            'drizzle': 'DRIZZLE',
            'thunderstorm': 'STORM',
            'snow': 'SNOWY',
            'mist': 'MISTY',
            'fog': 'FOGGY'
        }
        
        return {
            'temp': int(data['main']['temp']),
            'pressure': data['main']['pressure'],
            'location': data['name'],
            'humidity': data['main']['humidity'],
            'weather': weather_status.get(weather_main, 'CLEAR'),
            'wind_speed': data.get('wind', {}).get('speed', 0)
        }
    except Exception as e:
        print(f"[Weather] API error: {e}")
        return {
            'temp': 28,
            'pressure': 1013,
            'location': 'Jaipur',
            'humidity': 65,
            'weather': 'CLEAR',
            'wind_speed': 5.2
        }

def draw_digital_text(surface, text, x, y, font, color=CYAN, glow=True):
    """Draw text with digital glow effect"""
    if glow:
        for offset in [(1,1), (-1,-1), (1,-1), (-1,1), (0,1), (0,-1), (1,0), (-1,0)]:
            glow_surface = font.render(text, True, (color[0]//4, color[1]//4, color[2]//4))
            surface.blit(glow_surface, (x + offset[0], y + offset[1]))
    
    text_surface = font.render(text, True, color)
    surface.blit(text_surface, (x, y))
    return text_surface.get_width()

def main():
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("J.A.R.V.I.S Enhanced Professional Interface")
    clock = pygame.time.Clock()
    
    try:
        font_large = pygame.font.Font(None, 32)
        font_medium = pygame.font.Font(None, 20)
        font_small = pygame.font.Font(None, 16)
        font_tiny = pygame.font.Font(None, 14)
    except:
        font_large = pygame.font.Font(None, 32)
        font_medium = pygame.font.Font(None, 20)
        font_small = pygame.font.Font(None, 16)
        font_tiny = pygame.font.Font(None, 14)
    
    video_bg = VideoBackground("video.mp4")
    enhanced_camera = EnhancedCamera()  # Enhanced camera with detection
    digital_font = DigitalFont()
    
    # Widget positioning
    widget_width = 200
    widget_spacing = 8
    widgets_start_x = WIDTH - widget_width - 20
    widgets_start_y = 30
    
    # Enhanced camera widget positioning (larger for detection display)
    camera_width = 300  # Increased size
    camera_height = 200  # Increased size
    camera_x = 20
    camera_y = HEIGHT - camera_height - 80
    
    # Detection info widget (next to camera)
    detection_width = 250
    detection_height = 120
    detection_x = camera_x + camera_width + 20
    detection_y = camera_y + camera_height - detection_height
    
    # Initialize widgets
    time_widget = ProfessionalWidget(widgets_start_x, widgets_start_y, widget_width, 60, "SYSTEM TIME")
    weather_widget = ProfessionalWidget(widgets_start_x, widgets_start_y + 70, widget_width, 120, "ENVIRONMENT")
    system_widget = ProfessionalWidget(widgets_start_x, widgets_start_y + 200, widget_width, 80, "SYSTEM STATUS")
    camera_widget = ProfessionalWidget(camera_x, camera_y, camera_width, camera_height, "ENHANCED VISION")
    detection_widget = ProfessionalWidget(detection_x, detection_y, detection_width, detection_height, "DETECTION DATA")
    
    weather_data = get_weather_data()
    last_weather_update = 0
    running = True
    last_time = pygame.time.get_ticks()
    
    print("[UI] JARVIS Enhanced Interface started")
    if DETECTION_AVAILABLE:
        print("[UI] AI Detection: ENABLED")
    else:
        print("[UI] AI Detection: DISABLED")
    
    while running:
        current_time = pygame.time.get_ticks()
        dt = (current_time - last_time) / 1000.0
        last_time = current_time
        
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_q:
                    running = False
                    
        # Update weather data every minute
        if current_time / 1000.0 - last_weather_update > 60:
            weather_data = get_weather_data()
            last_weather_update = current_time / 1000.0
            
        # Update animations
        time_widget.update(dt)
        weather_widget.update(dt)
        system_widget.update(dt)
        camera_widget.update(dt)
        detection_widget.update(dt)
        
        # Draw background video
        video_frame = video_bg.get_frame()
        if video_frame:
            screen.blit(video_frame, (0, 0))
        else:
            screen.fill(BLACK)
            
        # Draw time widget
        time_widget.draw_background(screen)
        now = datetime.now()
        time_str = now.strftime("%H:%M:%S")
        date_str = now.strftime("%d/%m/%Y")
        time_x = time_widget.x + 10
        draw_digital_text(screen, time_str, time_x, time_widget.y + 15, font_large, CYAN)
        draw_digital_text(screen, date_str, time_x, time_widget.y + 40, font_small, LIGHT_BLUE, False)
        
        # Draw weather widget
        weather_widget.draw_background(screen)
        
        wx = weather_widget.x + 10
        wy = weather_widget.y + 12
        
        draw_digital_text(screen, weather_data['location'], wx, wy, font_small, ACCENT_BLUE, False)
        temp_str = f"{weather_data['temp']}°C"
        draw_digital_text(screen, temp_str, wx, wy + 18, font_large, WHITE)
        draw_digital_text(screen, weather_data['weather'], wx, wy + 45, font_medium, CYAN, False)
        
        humidity_str = f"HUM: {weather_data['humidity']}%"
        pressure_str = f"PRS: {weather_data['pressure']} hPa"
        wind_str = f"WND: {weather_data['wind_speed']:.1f} m/s"
        
        draw_digital_text(screen, humidity_str, wx, wy + 70, font_tiny, LIGHT_BLUE, False)
        draw_digital_text(screen, pressure_str, wx, wy + 85, font_tiny, LIGHT_BLUE, False)
        draw_digital_text(screen, wind_str, wx, wy + 100, font_tiny, LIGHT_BLUE, False)
        
        # Draw system widget
        system_widget.draw_background(screen)
        
        sx = system_widget.x + 10
        sy = system_widget.y + 12
        
        # Update system status based on detection availability
        ai_status = "ACTIVE" if DETECTION_AVAILABLE else "OFFLINE"
        ai_color = ACCENT_BLUE if DETECTION_AVAILABLE else RED
        
        status_items = [
            ("NETWORK", "ONLINE", CYAN),
            ("POWER", "STABLE", CYAN),
            ("AI CORE", ai_status, ai_color)
        ]
        
        for i, (label, status, color) in enumerate(status_items):
            y_pos = sy + i * 18
            
            dot_color = color if status in ["ONLINE", "STABLE", "ACTIVE"] else RED
            pygame.draw.circle(screen, dot_color, (sx + 5, y_pos + 7), 3)
            
            if status in ["ONLINE", "STABLE", "ACTIVE"]:
                glow_size = 3 + int(math.sin(time_widget.animation_time * 4) * 2)
                glow_surface = pygame.Surface((glow_size*2, glow_size*2), pygame.SRCALPHA)
                pygame.draw.circle(glow_surface, (*dot_color, 50), (glow_size, glow_size), glow_size)
                screen.blit(glow_surface, (sx + 5 - glow_size, y_pos + 7 - glow_size))
            
            draw_digital_text(screen, label, sx + 15, y_pos, font_tiny, LIGHT_BLUE, False)
            draw_digital_text(screen, status, sx + 80, y_pos, font_tiny, color, False)
        
        # Draw enhanced camera widget
        camera_widget.draw_background(screen)
        
        # Get camera feed with detection
        camera_frame, detection_info = enhanced_camera.get_frame(camera_width - 20, camera_height - 30)
        if camera_frame:
            # Position camera feed inside the widget
            feed_x = camera_widget.x + 10
            feed_y = camera_widget.y + 20
            screen.blit(camera_frame, (feed_x, feed_y))
            
            # Draw camera overlay effects
            overlay_surface = pygame.Surface((camera_width - 20, camera_height - 30), pygame.SRCALPHA)
            
            # Add scanning line effect
            scan_y = int((current_time // 50) % (camera_height - 30))
            pygame.draw.line(overlay_surface, (0, 255, 255, 80), (0, scan_y), (camera_width - 20, scan_y), 1)
            
            # Add corner brackets
            bracket_size = 15
            bracket_color = (0, 255, 255, 180)
            # Top-left bracket
            pygame.draw.lines(overlay_surface, bracket_color, False, [(0, bracket_size), (0, 0), (bracket_size, 0)], 2)
            # Top-right bracket
            pygame.draw.lines(overlay_surface, bracket_color, False, [(camera_width-20-bracket_size, 0), (camera_width-20, 0), (camera_width-20, bracket_size)], 2)
            # Bottom-left bracket
            pygame.draw.lines(overlay_surface, bracket_color, False, [(0, camera_height-30-bracket_size), (0, camera_height-30), (bracket_size, camera_height-30)], 2)
            # Bottom-right bracket
            pygame.draw.lines(overlay_surface, bracket_color, False, [(camera_width-20-bracket_size, camera_height-30), (camera_width-20, camera_height-30), (camera_width-20, camera_height-30-bracket_size)], 2)
            
            screen.blit(overlay_surface, (feed_x, feed_y))
        else:
            # Draw "NO SIGNAL" text if camera is not available
            no_signal_x = camera_widget.x + camera_widget.width // 2 - 40
            no_signal_y = camera_widget.y + camera_widget.height // 2
            draw_digital_text(screen, "NO SIGNAL", no_signal_x, no_signal_y, font_tiny, RED, False)
            detection_info = {}
        
        # Draw camera widget title
        draw_digital_text(screen, "ENHANCED VISION", camera_widget.x + 10, camera_widget.y + 3, font_tiny, ACCENT_BLUE, False)
        
        # Draw detection info widget
        detection_widget.draw_background(screen)
        
        dx = detection_widget.x + 10
        dy = detection_widget.y + 12
        
        # Draw detection widget title
        draw_digital_text(screen, "DETECTION DATA", detection_widget.x + 10, detection_widget.y + 3, font_tiny, ACCENT_BLUE, False)
        
        if detection_info:
            # Draw object detection info
            objects = detection_info.get('objects', {})
            if objects:
                draw_digital_text(screen, "OBJECTS:", dx, dy, font_tiny, LIGHT_BLUE, False)
                y_offset = 15
                for obj, count in list(objects.items())[:4]:  # Show top 4 objects
                    obj_text = f"{obj}: {count}"
                    draw_digital_text(screen, obj_text, dx + 10, dy + y_offset, font_tiny, CYAN, False)
                    y_offset += 12
            else:
                draw_digital_text(screen, "OBJECTS: NONE", dx, dy, font_tiny, LIGHT_BLUE, False)
            
            # Draw emotion detection info
            emotions = detection_info.get('emotions', {})
            faces_count = detection_info.get('faces_detected', 0)
            
            emo_y = dy + 60
            draw_digital_text(screen, f"FACES: {faces_count}", dx, emo_y, font_tiny, LIGHT_BLUE, False)
            
            if emotions and 'primary' in emotions:
                primary = emotions['primary']
                emotion_text = f"EMOTION: {primary['emotion']}"
                confidence_text = f"CONF: {primary['confidence']:.0f}%"
                
                # Color-code emotion
                emotion_colors = {
                    'Happy': GREEN,
                    'Neutral': LIGHT_BLUE,
                    'Sad': (100, 100, 255),
                    'Angry': RED,
                    'Surprised': ORANGE,
                    'Fearful': (255, 100, 255),
                    'Disgusted': (255, 255, 100)
                }
                emotion_color = emotion_colors.get(primary['emotion'], CYAN)
                
                draw_digital_text(screen, emotion_text, dx, emo_y + 15, font_tiny, emotion_color, False)
                draw_digital_text(screen, confidence_text, dx, emo_y + 27, font_tiny, LIGHT_BLUE, False)
            else:
                draw_digital_text(screen, "EMOTION: ANALYZING", dx, emo_y + 15, font_tiny, ORANGE, False)
        else:
            draw_digital_text(screen, "AI ANALYSIS:", dx, dy, font_tiny, LIGHT_BLUE, False)
            draw_digital_text(screen, "INITIALIZING...", dx + 10, dy + 15, font_tiny, ORANGE, False)
        
        # Draw scanning lines for all widgets
        for widget in [time_widget, weather_widget, system_widget, camera_widget, detection_widget]:
            scan_y = widget.y + (current_time // 100) % widget.height
            scan_surface = pygame.Surface((widget.width, 2), pygame.SRCALPHA)
            pygame.draw.rect(scan_surface, (0, 255, 255, 30), (0, 0, widget.width, 2))
            screen.blit(scan_surface, (widget.x, scan_y))

        # Draw corner accents
        corner_length = 25
        corner_offset = int(math.sin(time_widget.animation_time) * 3)
        
        pygame.draw.line(screen, ACCENT_BLUE, 
                        (WIDTH - corner_length - corner_offset, 10), 
                        (WIDTH - 10, 10), 2)
        pygame.draw.line(screen, ACCENT_BLUE, 
                        (WIDTH - 10, 10), 
                        (WIDTH - 10, corner_length + corner_offset), 2)

        # Enhanced status bar with detection info
        status_height = 25
        status_surface = pygame.Surface((WIDTH, status_height), pygame.SRCALPHA)
        pygame.draw.rect(status_surface, (0, 20, 40, 150), (0, 0, WIDTH, status_height))
        pygame.draw.line(status_surface, ACCENT_BLUE, (0, 0), (WIDTH, 0), 1)
        
        # Include detection status in status bar
        detection_status = "ENABLED" if DETECTION_AVAILABLE else "DISABLED"
        status_text = f"JARVIS v2.1 | STATUS: OPERATIONAL | UPTIME: {current_time//1000//60:02d}:{current_time//1000%60:02d} | AI DETECTION: {detection_status}"
        status_x = 20
        draw_digital_text(status_surface, status_text, status_x, 8, font_tiny, LIGHT_BLUE, False)
        
        screen.blit(status_surface, (0, HEIGHT - status_height))
        
        pygame.display.flip()
        clock.tick(FPS)
    
    print("[UI] Shutting down JARVIS...")
    
    # Cleanup
    if video_bg.cap:
        video_bg.cap.release()
    enhanced_camera.release()
    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()