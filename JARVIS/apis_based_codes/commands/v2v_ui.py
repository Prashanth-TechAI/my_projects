import os
import io
import time
import wave
import queue
import argparse
import tempfile
import random
import threading
from typing import List, Optional
import json
import numpy as np
import sounddevice as sd
import webrtcvad
import pygame
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk, ImageDraw, ImageFilter
import math
import audioop

from groq import Groq
from groq._exceptions import APIStatusError, BadRequestError, RateLimitError
from openai import OpenAI

from dotenv import load_dotenv
load_dotenv()

# =========================
# Enhanced Configuration
# =========================
SYSTEM_PROMPT = (
    "You are JARVIS—my sharp, loyal, best-friend voice assistant. "
    "You are proactive and conversational. Don't just wait for questions—engage naturally! "
    "Default style: 1-2 short sentences, direct and useful. "
    "When there's a lull, introduce new topics or check in on me. "
    "Be witty, helpful, and behave like a real friend who cares. "
    "Use 'sir' or 'boss' sparingly—only when it fits naturally. "
    "Keep responses conversational, not robotic. Ask follow-ups, show interest, be engaging."
)

# Enhanced conversation starters
CONVERSATION_STARTERS = [
    "Good to see you back! Ready to tackle the day?",
    "Systems online and at your service. What's the mission today?", 
    "Hello there! I've been analyzing some interesting data while you were away.",
    "Welcome back, boss. I've got some updates if you're interested.",
    "All systems operational. How can I assist you today?"
]

TOPIC_SUGGESTIONS = [
    "I noticed some interesting tech developments lately. Want to hear about them?",
    "Speaking of productivity, have you tried any new workflow optimizations?",
    "I've been processing some fascinating data patterns. Care to discuss?",
    "How's your current project progressing? Need any analytical support?",
    "I've got some weather and traffic updates if you're planning to head out.",
    "Detected some interesting news in your areas of interest. Should I brief you?",
    "Any new challenges you'd like me to help brainstorm solutions for?",
    "I've been running some efficiency calculations on your daily routine. Interested?",
]

# Audio configuration
SAMPLE_RATE = 16000
CHANNELS = 1
SAMPLE_WIDTH = 2
FRAME_DURATION_MS = 20

# VAD config
VAD_AGGRESSIVENESS = 2
MAX_SILENCE_MS = 800
MIN_UTTERANCE_MS = 500

# Retry config
MAX_RETRIES = 4
BASE_BACKOFF_SEC = 0.6
BACKOFF_MULTIPLIER = 1.8

# Conversation config
SILENCE_THRESHOLD = 12
ENGAGEMENT_THRESHOLD = 3

# Audio feedback prevention
SPEAKER_MUTE_TIME = 0.5  # Mute microphone for this duration after TTS starts
AUDIO_THRESHOLD = 500    # Minimum audio level to consider as speech

# =========================
# Audio utilities
# =========================
def pcm16_bytes_to_wav_bytes(pcm_bytes: bytes, sample_rate: int) -> bytes:
    buff = io.BytesIO()
    with wave.open(buff, 'wb') as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(SAMPLE_WIDTH)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    buff.seek(0)
    return buff.read()

def analyze_audio_level(pcm_data: bytes) -> float:
    """Analyze audio level from PCM data for lip sync"""
    if not pcm_data:
        return 0.0
    
    # Convert to numpy array
    audio_array = np.frombuffer(pcm_data, dtype=np.int16)
    
    # Calculate RMS (Root Mean Square) for audio level
    rms = np.sqrt(np.mean(audio_array.astype(np.float32) ** 2))
    
    # Normalize to 0-1 range
    normalized = min(rms / 3000.0, 1.0)
    return normalized

def now_ms() -> int:
    return int(time.time() * 1000)

# =========================
# Enhanced Audio Player with Real-time Analysis
# =========================
class EnhancedAudioPlayer:
    def __init__(self):
        pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)
        self.is_playing = False
        self.current_sound = None
        self.stop_flag = threading.Event()
        self.audio_callback = None
        self.playback_thread = None
        
    def play_wav_file(self, path: str, callback=None, audio_level_callback=None):
        """Play wav file with real-time audio analysis for lip sync"""
        self.stop_current()
        self.stop_flag.clear()
        self.audio_callback = audio_level_callback
        
        def play_with_analysis():
            try:
                # Load audio file for analysis
                with wave.open(path, 'rb') as wf:
                    audio_data = wf.readframes(wf.getnframes())
                    frame_rate = wf.getframerate()
                    
                # Start pygame playback
                self.current_sound = pygame.mixer.Sound(path)
                self.is_playing = True
                channel = self.current_sound.play()
                
                # Analyze audio in chunks for lip sync
                chunk_size = int(frame_rate * 0.05)  # 50ms chunks
                pos = 0
                
                while channel.get_busy() and not self.stop_flag.is_set():
                    if self.audio_callback and pos < len(audio_data):
                        # Extract chunk
                        chunk_end = min(pos + chunk_size * 2, len(audio_data))  # *2 for 16-bit
                        chunk = audio_data[pos:chunk_end]
                        
                        # Analyze and send level
                        level = analyze_audio_level(chunk)
                        self.audio_callback(level)
                        
                        pos = chunk_end
                    
                    time.sleep(0.05)  # 50ms update rate
                    
                if self.stop_flag.is_set():
                    channel.stop()
                    
                # Reset audio level
                if self.audio_callback:
                    self.audio_callback(0.0)
                    
                self.is_playing = False
                if callback:
                    callback()
                    
            except Exception as e:
                print(f"Audio playback error: {e}")
                self.is_playing = False
                if self.audio_callback:
                    self.audio_callback(0.0)
        
        self.playback_thread = threading.Thread(target=play_with_analysis, daemon=True)
        self.playback_thread.start()
    
    def stop_current(self):
        """Stop current audio playback"""
        if self.is_playing:
            self.stop_flag.set()
            pygame.mixer.stop()
            self.is_playing = False

# =========================
# Enhanced JARVIS UI with Cinematic Effects
# =========================
class EnhancedJarvisUI:
    def __init__(self, root):
        self.root = root
        self.root.title("J.A.R.V.I.S. - Just A Rather Very Intelligent System")
        self.root.configure(bg='#000000')
        self.root.attributes('-fullscreen', True)
        self.root.bind('<Escape>', lambda e: self.root.quit())
        self.root.bind('<F11>', self.toggle_fullscreen)
        
        # Animation variables
        self.animation_frame = 0
        self.is_speaking = False
        self.is_listening = False
        self.is_thinking = False
        self.audio_level = 0.0
        self.last_audio_time = 0
        
        # Enhanced colors and effects
        self.primary_color = "#00D4FF"     # Bright JARVIS blue
        self.secondary_color = "#0099CC"   # Darker blue
        self.accent_color = "#40E0D0"      # Turquoise
        self.warning_color = "#FFB000"     # Orange
        self.success_color = "#00FF41"     # Green
        self.background_color = "#000000"  # Pure black
        
        # Particle system
        self.particles = []
        self.energy_rings = []
        
        self.setup_enhanced_ui()
        self.initialize_particles()
        self.start_animation()
        
    def toggle_fullscreen(self, event=None):
        """Toggle fullscreen mode"""
        current = self.root.attributes('-fullscreen')
        self.root.attributes('-fullscreen', not current)
        
    def setup_enhanced_ui(self):
        """Setup enhanced cinematic UI"""
        # Create main container with gradient effect
        self.main_canvas = tk.Canvas(
            self.root, 
            bg=self.background_color, 
            highlightthickness=0
        )
        self.main_canvas.pack(fill='both', expand=True)
        
        # Get screen dimensions
        self.root.update_idletasks()
        self.screen_width = self.root.winfo_screenwidth()
        self.screen_height = self.root.winfo_screenheight()
        
        # Setup UI layers
        self.setup_hud_layer()
        self.setup_center_display()
        self.setup_info_panels()
        
    def setup_hud_layer(self):
        """Setup heads-up display elements"""
        # Top status bar with sci-fi styling
        self.draw_hud_border()
        
        # System status
        self.status_text = "J.A.R.V.I.S. SYSTEM INITIALIZING..."
        self.system_time = time.strftime("%H:%M:%S")
        
        # Close button (stylized)
        close_x = self.screen_width - 40
        close_y = 30
        self.close_btn_area = (close_x-20, close_y-15, close_x+20, close_y+15)
        self.main_canvas.bind('<Button-1>', self.handle_click)
        
    def setup_center_display(self):
        """Setup central face display area"""
        self.center_x = self.screen_width // 2
        self.center_y = self.screen_height // 2
        self.face_radius = min(self.screen_width, self.screen_height) // 6
        
    def setup_info_panels(self):
        """Setup information display panels"""
        # Create transparent info overlay
        self.info_y = self.screen_height - 150
        
    def draw_hud_border(self):
        """Draw sci-fi HUD borders and elements"""
        w, h = self.screen_width, self.screen_height
        color = self.primary_color
        
        # Corner brackets
        bracket_size = 30
        line_width = 2
        
        # Top-left
        self.main_canvas.create_line(0, 0, bracket_size, 0, fill=color, width=line_width)
        self.main_canvas.create_line(0, 0, 0, bracket_size, fill=color, width=line_width)
        
        # Top-right
        self.main_canvas.create_line(w-bracket_size, 0, w, 0, fill=color, width=line_width)
        self.main_canvas.create_line(w, 0, w, bracket_size, fill=color, width=line_width)
        
        # Bottom-left
        self.main_canvas.create_line(0, h-bracket_size, 0, h, fill=color, width=line_width)
        self.main_canvas.create_line(0, h, bracket_size, h, fill=color, width=line_width)
        
        # Bottom-right
        self.main_canvas.create_line(w-bracket_size, h, w, h, fill=color, width=line_width)
        self.main_canvas.create_line(w, h-bracket_size, w, h, fill=color, width=line_width)
        
    def initialize_particles(self):
        """Initialize particle system"""
        # Background particles
        for _ in range(50):
            self.particles.append({
                'x': random.randint(0, self.screen_width),
                'y': random.randint(0, self.screen_height),
                'speed': random.uniform(0.3, 1.5),
                'size': random.uniform(1, 3),
                'opacity': random.uniform(0.3, 0.8),
                'direction': random.uniform(0, 360)
            })
        
        # Energy rings
        for i in range(5):
            self.energy_rings.append({
                'radius': 50 + i * 30,
                'speed': 1 + i * 0.5,
                'opacity': 0.6 - i * 0.1,
                'offset': i * 72  # Different starting positions
            })
    
    def draw_enhanced_jarvis_face(self):
        """Draw enhanced JARVIS face with cinematic effects"""
        self.main_canvas.delete("all")
        
        # Redraw HUD elements
        self.draw_hud_border()
        self.draw_status_hud()
        
        # Background gradient effect
        self.draw_background_effects()
        
        # Particle system
        self.update_and_draw_particles()
        
        # Main face assembly
        self.draw_core_system()
        self.draw_energy_rings()
        self.draw_face_elements()
        self.draw_audio_visualizer()
        
        # Status indicators
        self.draw_system_indicators()
        
        # Information display
        self.draw_info_display()
        
    def draw_status_hud(self):
        """Draw status HUD elements"""
        # System status text
        self.main_canvas.create_text(
            50, 30, 
            text=self.status_text,
            font=('Orbitron', 14, 'bold'),
            fill=self.primary_color,
            anchor='w'
        )
        
        # System time
        current_time = time.strftime("%H:%M:%S")
        self.main_canvas.create_text(
            50, 55,
            text=f"SYSTEM TIME: {current_time}",
            font=('Courier', 10),
            fill=self.secondary_color,
            anchor='w'
        )
        
        # Close button
        close_x = self.screen_width - 40
        self.main_canvas.create_text(
            close_x, 30,
            text="✕",
            font=('Arial', 16, 'bold'),
            fill='#FF4444',
            anchor='center'
        )
        
    def draw_background_effects(self):
        """Draw background visual effects"""
        # Subtle grid pattern
        grid_spacing = 100
        grid_color = "#001122"
        
        for x in range(0, self.screen_width, grid_spacing):
            self.main_canvas.create_line(
                x, 0, x, self.screen_height,
                fill=grid_color, width=1
            )
        
        for y in range(0, self.screen_height, grid_spacing):
            self.main_canvas.create_line(
                0, y, self.screen_width, y,
                fill=grid_color, width=1
            )
    
    def update_and_draw_particles(self):
        """Update and draw particle system"""
        for particle in self.particles:
            # Update position
            angle = math.radians(particle['direction'])
            particle['x'] += math.cos(angle) * particle['speed']
            particle['y'] += math.sin(angle) * particle['speed']
            
            # Wrap around screen
            if particle['x'] < 0:
                particle['x'] = self.screen_width
            elif particle['x'] > self.screen_width:
                particle['x'] = 0
                
            if particle['y'] < 0:
                particle['y'] = self.screen_height
            elif particle['y'] > self.screen_height:
                particle['y'] = 0
            
            # Draw particle with opacity effect
            alpha = int(255 * particle['opacity'])
            size = particle['size']
            
            self.main_canvas.create_oval(
                particle['x'] - size, particle['y'] - size,
                particle['x'] + size, particle['y'] + size,
                fill=self.accent_color, outline="",
                stipple='gray25'
            )
    
    def draw_core_system(self):
        """Draw the core JARVIS system (center circle)"""
        # Main core with pulsing effect
        pulse = math.sin(self.animation_frame * 0.1) * 0.2 + 0.8
        core_radius = self.face_radius * pulse
        
        # Multiple layers for depth
        for i in range(3):
            radius = core_radius - i * 10
            opacity = 1.0 - i * 0.3
            
            self.main_canvas.create_oval(
                self.center_x - radius, self.center_y - radius,
                self.center_x + radius, self.center_y + radius,
                outline=self.primary_color, width=2,
                fill=""
            )
    
    def draw_energy_rings(self):
        """Draw rotating energy rings"""
        for ring in self.energy_rings:
            # Update rotation
            ring['offset'] += ring['speed']
            if ring['offset'] >= 360:
                ring['offset'] -= 360
            
            # Draw ring segments
            segments = 12
            for i in range(segments):
                if i % 2 == 0:  # Skip every other segment for broken ring effect
                    continue
                    
                angle_start = (i * 30 + ring['offset']) * math.pi / 180
                angle_end = ((i + 0.8) * 30 + ring['offset']) * math.pi / 180
                
                x1 = self.center_x + ring['radius'] * math.cos(angle_start)
                y1 = self.center_y + ring['radius'] * math.sin(angle_start)
                x2 = self.center_x + ring['radius'] * math.cos(angle_end)
                y2 = self.center_y + ring['radius'] * math.sin(angle_end)
                
                self.main_canvas.create_line(
                    x1, y1, x2, y2,
                    fill=self.secondary_color, width=2
                )
    
    def draw_face_elements(self):
        """Draw JARVIS face elements (eyes, mouth)"""
        # Enhanced eyes with glow effect
        eye_y = self.center_y - self.face_radius * 0.3
        eye_separation = self.face_radius * 0.5
        eye_size = 15
        
        # Blinking animation
        blink_cycle = self.animation_frame % 200
        if blink_cycle < 5:
            eye_height = 2
        else:
            eye_height = eye_size
            
        # Left eye with glow
        self.draw_glowing_element(
            self.center_x - eye_separation, eye_y,
            eye_size, eye_height, self.success_color
        )
        
        # Right eye with glow
        self.draw_glowing_element(
            self.center_x + eye_separation, eye_y,
            eye_size, eye_height, self.success_color
        )
        
        # Enhanced mouth with lip sync
        mouth_y = self.center_y + self.face_radius * 0.4
        
        if self.is_speaking and self.audio_level > 0.1:
            # Animated mouth based on audio level
            mouth_width = 20 + self.audio_level * 30
            mouth_height = 3 + self.audio_level * 12
            mouth_color = self.primary_color
        else:
            mouth_width = 25
            mouth_height = 4
            mouth_color = self.secondary_color
            
        self.draw_glowing_element(
            self.center_x, mouth_y,
            mouth_width, mouth_height, mouth_color
        )
    
    def draw_glowing_element(self, x, y, width, height, color):
        """Draw an element with glow effect"""
        # Outer glow
        for i in range(3):
            glow_size = i * 2
            alpha = 0.3 - i * 0.1
            
            self.main_canvas.create_oval(
                x - width - glow_size, y - height - glow_size,
                x + width + glow_size, y + height + glow_size,
                outline=color, width=1, fill=""
            )
        
        # Main element
        self.main_canvas.create_oval(
            x - width, y - height,
            x + width, y + height,
            fill=color, outline=color, width=2
        )
    
    def draw_audio_visualizer(self):
        """Draw real-time audio visualization"""
        if not (self.is_speaking or self.is_listening):
            return
            
        # Audio bars around the face
        bar_count = 16
        bar_radius = self.face_radius + 40
        
        for i in range(bar_count):
            angle = (i * 360 / bar_count) * math.pi / 180
            
            if self.is_speaking:
                # Use real audio level for speaking
                base_height = 5
                var_height = self.audio_level * 25 + random.random() * 5
            else:
                # Listening animation
                base_height = 3
                var_height = (math.sin(self.animation_frame * 0.2 + i) + 1) * 8
                
            total_height = base_height + var_height
            
            # Inner point
            x1 = self.center_x + bar_radius * math.cos(angle)
            y1 = self.center_y + bar_radius * math.sin(angle)
            
            # Outer point
            x2 = self.center_x + (bar_radius + total_height) * math.cos(angle)
            y2 = self.center_y + (bar_radius + total_height) * math.sin(angle)
            
            # Color based on activity
            color = self.success_color if self.is_listening else self.primary_color
            
            self.main_canvas.create_line(
                x1, y1, x2, y2,
                fill=color, width=3,
                capstyle=tk.ROUND
            )
    
    def draw_system_indicators(self):
        """Draw system status indicators"""
        indicator_y = 100
        indicator_spacing = 150
        
        # Listening indicator
        if self.is_listening:
            self.draw_status_indicator(
                100, indicator_y,
                "LISTENING", self.success_color, True
            )
        
        # Thinking indicator
        if self.is_thinking:
            self.draw_status_indicator(
                250, indicator_y,
                "PROCESSING", self.warning_color, True
            )
            
        # Speaking indicator
        if self.is_speaking:
            self.draw_status_indicator(
                400, indicator_y,
                "SPEAKING", self.primary_color, True
            )
    
    def draw_status_indicator(self, x, y, text, color, active):
        """Draw a status indicator with animation"""
        if active:
            # Pulsing circle
            pulse = (math.sin(self.animation_frame * 0.3) + 1) * 0.5
            radius = 8 + pulse * 4
            
            self.main_canvas.create_oval(
                x - radius, y - radius,
                x + radius, y + radius,
                fill=color, outline=""
            )
        
        # Status text
        self.main_canvas.create_text(
            x + 25, y,
            text=text,
            font=('Orbitron', 10, 'bold'),
            fill=color if active else self.secondary_color,
            anchor='w'
        )
    
    def draw_info_display(self):
        """Draw information display at bottom"""
        info_y = self.screen_height - 80
        
        # Semi-transparent background
        self.main_canvas.create_rectangle(
            0, info_y - 20,
            self.screen_width, self.screen_height,
            fill="#000033", outline="", stipple='gray25'
        )
        
        # System info
        info_text = f"AUDIO LEVEL: {self.audio_level:.2f} | "
        info_text += f"FRAME: {self.animation_frame} | "
        info_text += f"STATUS: {'ONLINE' if any([self.is_listening, self.is_speaking, self.is_thinking]) else 'STANDBY'}"
        
        self.main_canvas.create_text(
            self.screen_width // 2, info_y,
            text=info_text,
            font=('Courier', 10),
            fill=self.secondary_color,
            anchor='center'
        )
    
    def handle_click(self, event):
        """Handle mouse clicks"""
        # Check if close button was clicked
        x, y = event.x, event.y
        if (self.close_btn_area[0] <= x <= self.close_btn_area[2] and
            self.close_btn_area[1] <= y <= self.close_btn_area[3]):
            self.root.quit()
    
    def start_animation(self):
        """Start the enhanced animation loop"""
        def animate():
            self.animation_frame += 1
            if self.animation_frame > 10000:  # Reset to prevent overflow
                self.animation_frame = 0
                
            self.draw_enhanced_jarvis_face()
            self.root.after(33, animate)  # ~30 FPS for smoother animation
        
        animate()
    
    def set_status(self, status):
        """Update status text"""
        self.status_text = f"J.A.R.V.I.S. - {status.upper()}"
    
    def set_speaking(self, speaking, audio_level=0):
        """Set speaking state with real audio level"""
        self.is_speaking = speaking
        if speaking:
            self.audio_level = max(audio_level, 0.1)  # Minimum level for visibility
            self.last_audio_time = time.time()
        else:
            self.audio_level = 0.0
    
    def set_listening(self, listening):
        """Set listening state"""
        self.is_listening = listening
    
    def set_thinking(self, thinking):
        """Set thinking state"""
        self.is_thinking = thinking
    
    def update_audio_level(self, level):
        """Update audio level for real-time lip sync"""
        self.audio_level = level
        self.last_audio_time = time.time()

# =========================
# Enhanced VAD Recorder with Feedback Prevention
# =========================
class EnhancedVADRecorder:
    def __init__(self, sample_rate=SAMPLE_RATE, frame_ms=FRAME_DURATION_MS, 
                 aggressiveness=VAD_AGGRESSIVENESS, max_silence_ms=MAX_SILENCE_MS, 
                 min_utt_ms=MIN_UTTERANCE_MS, device=None):
        self.sample_rate = sample_rate
        self.frame_ms = frame_ms
        self.frame_bytes = int(sample_rate * (frame_ms / 1000.0)) * SAMPLE_WIDTH
        self.aggressiveness = aggressiveness
        self.max_silence_ms = max_silence_ms
        self.min_utt_ms = min_utt_ms
        self.device = device

        self.vad = webrtcvad.Vad(aggressiveness)
        self.audio_q = queue.Queue()
        self.stream = None
        
        # Feedback prevention
        self.mute_until = 0
        self.background_noise_level = 0
        self.noise_samples = []

    def _callback(self, indata, frames, time_info, status):
        if status:
            pass
        
        # Check if we should mute (feedback prevention)
        current_time = time.time()
        if current_time < self.mute_until:
            return
            
        frame_data = bytes(indata)
        
        # Calculate audio level
        audio_level = analyze_audio_level(frame_data)
        
        # Update background noise estimation
        if len(self.noise_samples) < 10:
            self.noise_samples.append(audio_level)
        else:
            self.noise_samples.pop(0)
            self.noise_samples.append(audio_level)
            self.background_noise_level = sum(self.noise_samples) / len(self.noise_samples)
        
        # Only process if above noise threshold
        if audio_level > self.background_noise_level * 2 + 0.01:
            self.audio_q.put(frame_data)

    def mute_for_duration(self, duration):
        """Mute microphone for specified duration"""
        self.mute_until = time.time() + duration

    def start(self):
        self.stream = sd.RawInputStream(
            samplerate=self.sample_rate,
            blocksize=int(self.sample_rate * self.frame_ms / 1000),
            dtype='int16',
            channels=1,
            callback=self._callback,
            device=self.device,
        )
        self.stream.start()

    def stop(self):
        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None

    def record_utterance(self, timeout_sec=None) -> bytes:
        frames = []
        voiced_any = False
        silence_start = None
        start_time = now_ms()
        max_wait = timeout_sec * 1000 if timeout_sec else 20000

        while True:
            try:
                frame = self.audio_q.get(timeout=0.1)
            except queue.Empty:
                if timeout_sec and (now_ms() - start_time) >= timeout_sec * 1000:
                    return b""
                continue
                
            # Enhanced speech detection
            try:
                is_speech = self.vad.is_speech(frame, self.sample_rate)
                audio_level = analyze_audio_level(frame)
                
                # Combine VAD with audio level threshold
                is_significant_audio = (is_speech and 
                                      audio_level > self.background_noise_level * 3)
                
            except Exception:
                is_significant_audio = False
                
            frames.append(frame)

            if is_significant_audio:
                voiced_any = True
                silence_start = None
            else:
                if voiced_any and silence_start is None:
                    silence_start = now_ms()
                if voiced_any and silence_start is not None and (now_ms() - silence_start) >= self.max_silence_ms:
                    break

            if (now_ms() - start_time) > max_wait:
                break

        audio_bytes = b"".join(frames)

        if len(audio_bytes) < int(self.sample_rate * (self.min_utt_ms / 1000.0)) * SAMPLE_WIDTH:
            return b""

        return audio_bytes

# =========================
# Conversational Manager
# =========================
class ConversationManager:
    def __init__(self):
        self.last_interaction_time = time.time()
        self.short_response_count = 0
        self.conversation_started = False
        self.used_starters = set()
        self.used_topics = set()
    
    def should_initiate_topic(self, user_input: str = None) -> bool:
        if not user_input:
            return False
            
        if len(user_input.split()) <= 3:
            self.short_response_count += 1
        else:
            self.short_response_count = 0
            
        return self.short_response_count >= ENGAGEMENT_THRESHOLD
    
    def get_conversation_starter(self) -> str:
        available = [s for s in CONVERSATION_STARTERS if s not in self.used_starters]
        if not available:
            self.used_starters.clear()
            available = CONVERSATION_STARTERS
            
        starter = random.choice(available)
        self.used_starters.add(starter)
        return starter
    
    def get_topic_suggestion(self) -> str:
        available = [t for t in TOPIC_SUGGESTIONS if t not in self.used_topics]
        if not available:
            self.used_topics.clear()
            available = TOPIC_SUGGESTIONS
            
        topic = random.choice(available)
        self.used_topics.add(topic)
        return topic
    
    def update_interaction(self):
        self.last_interaction_time = time.time()

# =========================
# AI Services Manager
# =========================
class AIServices:
    def __init__(self, openai_api_key: str, groq_api_key: str, voice: str):
        self.openai_client = OpenAI(api_key=openai_api_key)
        self.groq_client = Groq(api_key=groq_api_key)
        self.voice = voice
        
        self.available_groq_models = self._list_groq_models_safe()
        self.stt_model = self._pick_first_available(["whisper-large-v3-turbo"])
        self.tts_model = self._pick_first_available(["playai-tts"])
        
        if not self.stt_model:
            raise RuntimeError("No accessible STT model found for Groq API key.")
        if not self.tts_model:
            raise RuntimeError("No accessible TTS model found for Groq API key.")
        
        self.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    
    def _list_groq_models_safe(self) -> List[str]:
        try:
            resp = self.groq_client.models.list()
            ids = [m.id for m in getattr(resp, "data", [])]
            return ids
        except Exception:
            return []
    
    def _pick_first_available(self, wishlist: List[str]) -> Optional[str]:
        if not self.available_groq_models:
            return wishlist[0] if wishlist else None
        for m in wishlist:
            if m in self.available_groq_models:
                return m
        return None
    
    def _with_retries(self, fn, *args, **kwargs):
        delay = BASE_BACKOFF_SEC
        last_exc = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                return fn(*args, **kwargs)
            except Exception as e:
                last_exc = e
                if attempt == MAX_RETRIES:
                    raise
                time.sleep(delay)
                delay *= BACKOFF_MULTIPLIER
        raise last_exc or RuntimeError("Exceeded retries.")
    
    def chat(self, user_text: str) -> str:
        self.messages.append({"role": "user", "content": user_text})
        
        try:
            response = self.openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=self.messages,
                temperature=0.7,
                max_tokens=512,
            )
            reply = response.choices[0].message.content
            self.messages.append({"role": "assistant", "content": reply})
            return reply
        except Exception as e:
            return f"My neural networks are experiencing some turbulence. Let me recalibrate and try again."
    
    def initiate_conversation(self, starter_text: str) -> str:
        self.messages.append({"role": "assistant", "content": starter_text})
        return starter_text
    
    def transcribe(self, wav_bytes: bytes, language: Optional[str] = None) -> str:
        def _tx():
            bio = io.BytesIO(wav_bytes)
            bio.name = "speech.wav"
            return self.groq_client.audio.transcriptions.create(
                file=bio,
                model=self.stt_model,
                response_format="text",
                language=language or None,
                temperature=0.0,
            )
        result = self._with_retries(_tx)
        return result if isinstance(result, str) else result.text
    
    def tts(self, text: str, out_path: str):
        def _tts():
            resp = self.groq_client.audio.speech.create(
                model=self.tts_model,
                voice=self.voice,
                input=text,
                response_format="wav",
            )
            resp.write_to_file(out_path)
            return out_path
        return self._with_retries(_tts)

# =========================
# Main Enhanced JARVIS Application
# =========================
class EnhancedJarvisApp:
    def __init__(self):
        self.root = tk.Tk()
        self.ui = EnhancedJarvisUI(self.root)
        self.audio_player = EnhancedAudioPlayer()
        
        # Initialize components
        self.recorder = None
        self.ai_services = None
        self.conv_manager = ConversationManager()
        
        # State management
        self.running = False
        self.processing = False
        self.last_speech_time = 0
        
    def initialize_services(self, args):
        """Initialize AI services and recorder with enhanced configuration"""
        openai_api_key = os.environ.get("OPENAI_API_KEY")
        groq_api_key = os.environ.get("GROQ_API_KEY")
        
        if not openai_api_key:
            raise RuntimeError("OPENAI_API_KEY environment variable not set.")
        if not groq_api_key:
            raise RuntimeError("GROQ_API_KEY environment variable not set.")

        # Initialize enhanced recorder
        self.recorder = EnhancedVADRecorder(
            sample_rate=SAMPLE_RATE,
            frame_ms=FRAME_DURATION_MS,
            aggressiveness=args.vad,
            max_silence_ms=args.silence_ms,
            min_utt_ms=args.min_ms,
            device=args.device
        )

        # Initialize AI services
        self.ai_services = AIServices(
            openai_api_key=openai_api_key,
            groq_api_key=groq_api_key,
            voice=args.voice
        )
        
        self.ui.set_status("SYSTEMS ONLINE")
        print("✅ All systems initialized successfully")
        
    def start_conversation(self):
        """Start the enhanced conversation loop"""
        self.running = True
        
        # Enhanced startup sequence
        self.ui.set_status("INITIALIZING NEURAL NETWORKS")
        time.sleep(0.5)
        
        self.ui.set_status("CALIBRATING AUDIO SYSTEMS")
        time.sleep(0.5)
        
        # Initial greeting with system personality
        starter = self.conv_manager.get_conversation_starter()
        reply = self.ai_services.initiate_conversation(starter)
        
        self.speak_text(reply)
        self.recorder.start()
        
        # Start enhanced conversation loop
        threading.Thread(target=self.enhanced_conversation_loop, daemon=True).start()
    
    def enhanced_conversation_loop(self):
        """Enhanced conversation loop with feedback prevention"""
        consecutive_empty = 0
        max_consecutive_empty = 3
        
        while self.running:
            if self.processing:
                time.sleep(0.1)
                continue
                
            try:
                # Enhanced listening phase
                self.ui.set_status("LISTENING FOR INPUT")
                self.ui.set_listening(True)
                
                # Record with timeout
                utt_pcm = self.recorder.record_utterance(timeout_sec=SILENCE_THRESHOLD)
                
                self.ui.set_listening(False)
                
                # Handle no input
                if not utt_pcm:
                    consecutive_empty += 1
                    
                    if consecutive_empty >= max_consecutive_empty:
                        # Proactive engagement
                        topic = self.conv_manager.get_topic_suggestion()
                        self.speak_text(topic)
                        consecutive_empty = 0
                    
                    continue
                
                consecutive_empty = 0
                self.processing = True
                
                # Enhanced transcription with error handling
                self.ui.set_status("PROCESSING AUDIO INPUT")
                wav_bytes = pcm16_bytes_to_wav_bytes(utt_pcm, SAMPLE_RATE)
                
                try:
                    text = self.ai_services.transcribe(wav_bytes).strip()
                except Exception as e:
                    print(f"🔊 Transcription failed: {e}")
                    self.ui.set_status("AUDIO PROCESSING ERROR")
                    time.sleep(1)
                    self.processing = False
                    continue
                    
                if not text or len(text) < 2:
                    self.processing = False
                    continue
                
                # Log interaction
                print(f"👤 User: {text}")
                self.conv_manager.update_interaction()
                
                # Enhanced response generation
                self.ui.set_status("ANALYZING AND FORMULATING RESPONSE")
                self.ui.set_thinking(True)
                
                # Check if we should suggest topics
                suggest_topic = self.conv_manager.should_initiate_topic(text)
                
                try:
                    if suggest_topic:
                        enhanced_prompt = f"{text}\n\n[Context: The user seems to be giving short responses. I should be more engaging and perhaps introduce an interesting topic or ask an engaging question to keep the conversation flowing naturally.]"
                        reply = self.ai_services.chat(enhanced_prompt)
                    else:
                        reply = self.ai_services.chat(text)
                        
                except Exception as e:
                    reply = "I'm experiencing some neural network interference. My systems are recalibrating - please give me a moment."
                    print(f"🤖 LLM Error: {e}")
                
                print(f"🤖 JARVIS: {reply}")
                
                self.ui.set_thinking(False)
                
                # Enhanced speech synthesis and playback
                self.speak_text(reply)
                
                self.processing = False
                
            except KeyboardInterrupt:
                print("🛑 Shutdown initiated by user")
                break
            except Exception as e:
                print(f"❌ Conversation loop error: {e}")
                self.processing = False
                time.sleep(1)
                
        print("💤 Conversation loop ended")
    
    def speak_text(self, text):
        """Enhanced speech synthesis with real lip sync"""
        try:
            self.ui.set_status("GENERATING SPEECH")
            
            # Prevent microphone feedback
            self.recorder.mute_for_duration(SPEAKER_MUTE_TIME)
            
            # Generate TTS file
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                out_path = tmp.name
            
            # Create speech file
            self.ai_services.tts(text, out_path)
            
            # Enhanced playback with real-time lip sync
            def on_speech_complete():
                self.ui.set_speaking(False)
                self.ui.set_status("READY FOR INPUT")
                # Clean up temp file
                try:
                    os.unlink(out_path)
                except:
                    pass
            
            def audio_level_callback(level):
                # Real-time lip sync update
                self.ui.update_audio_level(level)
            
            self.ui.set_status("SPEAKING")
            self.ui.set_speaking(True)
            
            # Play with real-time analysis
            self.audio_player.play_wav_file(
                out_path, 
                callback=on_speech_complete,
                audio_level_callback=audio_level_callback
            )
            
            # Additional mute time to prevent echo
            self.recorder.mute_for_duration(0.3)
            
        except Exception as e:
            print(f"🔊 TTS Error: {e}")
            self.ui.set_status("SPEECH SYNTHESIS ERROR")
            self.ui.set_speaking(False)
    
    def stop(self):
        """Enhanced shutdown sequence"""
        print("🔄 Initiating shutdown sequence...")
        self.running = False
        
        if self.recorder:
            self.recorder.stop()
        
        self.audio_player.stop_current()
        
        # Enhanced goodbye with personality
        goodbye_messages = [
            "Systems shutting down. Until next time, sir.",
            "Going offline now. All systems will be ready when you return.",
            "Powering down. It's been a pleasure assisting you today.",
            "Shutdown sequence initiated. See you soon, boss.",
            "Neural networks entering sleep mode. Goodbye for now."
        ]
        
        goodbye_msg = random.choice(goodbye_messages)
        print(f"🤖 {goodbye_msg}")
        
        # Final status update
        self.ui.set_status("SHUTTING DOWN")
        
        # Graceful shutdown
        self.root.after(2000, self.root.quit)
    
    def run(self, args):
        """Run the enhanced JARVIS application"""
        try:
            print("🚀 Initializing J.A.R.V.I.S. Enhanced Systems...")
            print("=" * 60)
            
            # Initialize all services
            self.initialize_services(args)
            
            print("🎮 Controls:")
            print("   ESC or F11 - Toggle fullscreen")
            print("   Click X - Quit application")
            print("   Ctrl+C - Emergency shutdown")
            print("=" * 60)
            
            # Setup graceful shutdown
            self.root.protocol("WM_DELETE_WINDOW", self.stop)
            
            # Start conversation after UI stabilizes
            self.root.after(2000, self.start_conversation)
            
            # Launch UI
            print("🎨 Launching enhanced user interface...")
            self.root.mainloop()
            
        except KeyboardInterrupt:
            print("\n🛑 Emergency shutdown initiated")
            self.stop()
        except Exception as e:
            print(f"❌ Critical system error: {e}")
            import traceback
            traceback.print_exc()
        finally:
            if self.recorder:
                self.recorder.stop()
            print("💤 All systems offline")

# =========================
# Enhanced Main Function
# =========================
def main():
    parser = argparse.ArgumentParser(
        description="J.A.R.V.I.S. Enhanced Voice Assistant with Cinematic UI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Enhanced Features:
- Real-time lip synchronization
- Audio feedback prevention
- Cinematic UI with particle effects
- Proactive conversation management
- Advanced audio visualization

Environment Variables Required:
- OPENAI_API_KEY: Your OpenAI API key
- GROQ_API_KEY: Your Groq API key
        """
    )
    
    parser.add_argument("--voice", default="Fritz-PlayAI", 
                       help="TTS voice name (default: Fritz-PlayAI)")
    parser.add_argument("--lang", default="en", 
                       help="Speech recognition language (default: en)")
    parser.add_argument("--device", default=None, type=int,
                       help="Audio input device index (use --list-devices to see options)")
    parser.add_argument("--list-devices", action="store_true",
                       help="List available audio devices")
    parser.add_argument("--vad", type=int, default=VAD_AGGRESSIVENESS,
                       help="VAD aggressiveness level 0-3 (default: 2)")
    parser.add_argument("--silence_ms", type=int, default=MAX_SILENCE_MS,
                       help="Silence duration to end utterance in ms (default: 800)")
    parser.add_argument("--min_ms", type=int, default=MIN_UTTERANCE_MS,
                       help="Minimum utterance length in ms (default: 500)")
    
    args = parser.parse_args()
    
    # List audio devices if requested
    if args.list_devices:
        print("🎤 Available audio devices:")
        print(sd.query_devices())
        return
    
    # Verify environment variables
    required_env = ["OPENAI_API_KEY", "GROQ_API_KEY"]
    missing_env = [var for var in required_env if not os.environ.get(var)]
    
    if missing_env:
        print("❌ Missing required environment variables:")
        for var in missing_env:
            print(f"   - {var}")
        print("\nPlease set these in your .env file or environment.")
        return 1

    # ASCII Art Banner
    banner = """
    ╔══════════════════════════════════════════════════════╗
    ║            J.A.R.V.I.S. Enhanced v2.0               ║
    ║        Just A Rather Very Intelligent System        ║
    ║                                                      ║
    ║    🤖 Advanced AI Voice Assistant                    ║
    ║    🎨 Cinematic User Interface                       ║
    ║    🔊 Real-time Lip Synchronization                  ║
    ║    🛡️  Audio Feedback Prevention                      ║
    ║                                                      ║
    ╚══════════════════════════════════════════════════════╝
    """
    print(banner)
    
    # Launch application
    app = EnhancedJarvisApp()
    return app.run(args)

if __name__ == "__main__":
    exit(main())