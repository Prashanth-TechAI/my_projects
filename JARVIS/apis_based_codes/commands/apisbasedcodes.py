import os
import io
import time
import wave
import queue
import argparse
import tempfile
import random
import re
from typing import List, Optional

import numpy as np
import sounddevice as sd
import webrtcvad
import simpleaudio as sa

from groq import Groq
from groq._exceptions import APIStatusError, BadRequestError, RateLimitError
from openai import OpenAI

from commands.commands_list import create_system_controller

from dotenv import load_dotenv
load_dotenv()  # Load environment variables from .env file if present

# =========================
# Defaults & Tunables
# =========================
SYSTEM_PROMPT = (
    "You are JARVIS—my sharp, loyal, best-friend voice assistant. "
    "You are proactive and conversational. Don't just wait for questions—engage naturally! "
    "You can execute system commands like opening applications, controlling volume, managing files, etc. "
    "When a user asks to perform system actions, acknowledge and execute them naturally. "
    "Default style: 1-2 short sentences, direct and useful. "
    "When there's a lull, introduce new topics or check in on me. "
    "Be witty, helpful, and behave like a real friend who cares. "
    "Use 'sir' or 'boss' sparingly—only when it fits naturally. "
    "Keep responses conversational, not robotic. Ask follow-ups, show interest, be engaging."
)

# Conversation starters and topic suggestions
CONVERSATION_STARTERS = [
    "Hey there! How's your day going so far?",
    "Good to see you! What's on the agenda today?",
    "Hello! How are you feeling today?",
    "Hey boss! What's the plan for today?",
    "Good day! I'm here and ready to help. How's everything?"
]

TOPIC_SUGGESTIONS = [
    "So, what's keeping you busy these days?",
    "Any interesting projects you're working on?",
    "How's work been treating you lately?",
    "Planning anything fun for the weekend?",
    "What's been on your mind recently?",
    "Any new hobbies or interests lately?",
    "How's the weather been for you?",
    "Watched anything good on TV recently?",
    "Read any interesting books lately?",
    "Any goals you're working towards?",
    "What's been the highlight of your week?",
    "Any exciting plans coming up?",
]

# STT models (we try in order) - Groq
PREFERRED_STT = [
    "whisper-large-v3-turbo"]

# TTS models (we try in order) - Groq
PREFERRED_TTS = [
    "playai-tts"       # English
]

# Reasonable default voice (change freely)
DEFAULT_TTS_VOICE = "Fritz-PlayAI"

# Audio config
SAMPLE_RATE = 16000
CHANNELS = 1
SAMPLE_WIDTH = 2
FRAME_DURATION_MS = 20

# VAD config
VAD_AGGRESSIVENESS = 2
MAX_SILENCE_MS = 600
MIN_UTTERANCE_MS = 400

# Retry config
MAX_RETRIES = 4
BASE_BACKOFF_SEC = 0.6
BACKOFF_MULTIPLIER = 1.8

# Conversation config
SILENCE_THRESHOLD = 10  # seconds of no input before suggesting new topic
ENGAGEMENT_THRESHOLD = 3  # number of short responses before topic change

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

def play_wav_file(path: str):
    wave_obj = sa.WaveObject.from_wave_file(path)
    play_obj = wave_obj.play()
    play_obj.wait_done()

def now_ms() -> int:
    return int(time.time() * 1000)

# =========================
# Command Parser
# =========================
class CommandParser:
    def __init__(self, system_controller):
        self.controller = system_controller
        self.command_patterns = {
            # Application commands
            r'open\s+(.+?)(?:\s+application|\s+app)?$': self._open_app,
            r'launch\s+(.+?)(?:\s+application|\s+app)?$': self._open_app,
            r'start\s+(.+?)(?:\s+application|\s+app)?$': self._open_app,
            r'close\s+(.+?)(?:\s+application|\s+app)?$': self._close_app,
            
            # Volume commands
            r'volume\s+(up|down|mute|unmute)(?:\s+(\d+))?': self._volume_control,
            r'turn\s+volume\s+(up|down)(?:\s+(\d+))?': self._volume_control,
            r'(mute|unmute)\s+volume': self._volume_control,
            r'set\s+volume\s+to\s+(\d+)': self._set_volume,
            
            # Brightness commands
            r'brightness\s+(up|down)(?:\s+(\d+))?': self._brightness_control,
            r'turn\s+brightness\s+(up|down)(?:\s+(\d+))?': self._brightness_control,
            r'set\s+brightness\s+to\s+(\d+)': self._set_brightness,
            
            # System commands
            r'(shutdown|restart|suspend|lock)\s+(?:the\s+)?(?:system|computer)?': self._system_power,
            r'lock\s+(?:the\s+)?screen': self._lock_screen,
            
            # Folder commands
            r'open\s+(.+?)\s+folder': self._open_folder,
            r'open\s+folder\s+(.+)': self._open_folder,
            
            # WiFi commands
            r'turn\s+wifi\s+(on|off)': self._wifi_control,
            r'wifi\s+(on|off)': self._wifi_control,
            r'connect\s+to\s+wifi\s+(.+)': self._wifi_connect,
            
            # System info commands
            r'(?:show|get|tell)\s+(?:me\s+)?system\s+(?:info|information)': self._system_info,
            r'(?:what\'s|how\'s)\s+(?:the\s+)?(?:system|cpu|memory|battery)': self._system_info,
            
            # Screenshot
            r'take\s+(?:a\s+)?screenshot': self._take_screenshot,
            
            # Terminal commands
            r'run\s+command\s+(.+)': self._run_terminal_command,
            r'execute\s+(.+)': self._run_terminal_command,
        }
    
    def parse_and_execute(self, text: str) -> tuple[bool, str]:
        """Parse user input and execute system commands if found"""
        text = text.lower().strip()
        
        for pattern, handler in self.command_patterns.items():
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                try:
                    return handler(match)
                except Exception as e:
                    return True, f"Command executed but encountered an issue: {str(e)}"
        
        return False, ""  # No command found
    
    def _open_app(self, match):
        app_name = match.group(1).strip()
        success, message = self.controller.open_application(app_name)
        return True, message
    
    def _close_app(self, match):
        app_name = match.group(1).strip()
        success, message = self.controller.close_application(app_name)
        return True, message
    
    def _volume_control(self, match):
        action = match.group(1)
        amount = int(match.group(2)) if match.group(2) else 10
        success, message = self.controller.adjust_volume(action, amount)
        return True, message
    
    def _set_volume(self, match):
        amount = int(match.group(1))
        success, message = self.controller.adjust_volume("set", amount)
        return True, message
    
    def _brightness_control(self, match):
        action = match.group(1)
        amount = int(match.group(2)) if match.group(2) else 10
        success, message = self.controller.adjust_brightness(action, amount)
        return True, message
    
    def _set_brightness(self, match):
        amount = int(match.group(1))
        success, message = self.controller.adjust_brightness("set", amount)
        return True, message
    
    def _system_power(self, match):
        action = match.group(1)
        success, message = self.controller.system_power(action)
        return True, message
    
    def _lock_screen(self, match):
        success, message = self.controller.system_power("lock")
        return True, message
    
    def _open_folder(self, match):
        folder_name = match.group(1).strip()
        success, message = self.controller.open_folder(folder_name)
        return True, message
    
    def _wifi_control(self, match):
        action = match.group(1)
        success, message = self.controller.wifi_control(action)
        return True, message
    
    def _wifi_connect(self, match):
        network_name = match.group(1).strip()
        success, message = self.controller.wifi_control("connect", network_name)
        return True, message
    
    def _system_info(self, match):
        info = self.controller.get_system_info()
        message = f"System Status: CPU {info.get('cpu_percent', 'N/A')}, Memory {info.get('memory_percent', 'N/A')}, Battery {info.get('battery_percent', 'N/A')}"
        return True, message
    
    def _take_screenshot(self, match):
        success, message = self.controller.take_screenshot()
        return True, message
    
    def _run_terminal_command(self, match):
        command = match.group(1).strip()
        success, message = self.controller.run_terminal_command(command)
        return True, message

# =========================
# VAD-based Mic Recorder
# =========================
class VADRecorder:
    def __init__(self, sample_rate=SAMPLE_RATE, frame_ms=FRAME_DURATION_MS, aggressiveness=VAD_AGGRESSIVENESS,
                 max_silence_ms=MAX_SILENCE_MS, min_utt_ms=MIN_UTTERANCE_MS, device=None):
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

    def _callback(self, indata, frames, time_info, status):
        if status:
            pass
        self.audio_q.put(bytes(indata))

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
                    return b""  # Timeout reached
                continue
                
            is_speech = self.vad.is_speech(frame, self.sample_rate)
            frames.append(frame)

            if is_speech:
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
        """Check if we should suggest a new topic"""
        if not user_input:
            return False
            
        # Check for short responses
        if len(user_input.split()) <= 3:
            self.short_response_count += 1
        else:
            self.short_response_count = 0
            
        # Suggest topic if too many short responses
        return self.short_response_count >= ENGAGEMENT_THRESHOLD
    
    def get_conversation_starter(self) -> str:
        """Get a conversation starter that hasn't been used recently"""
        available = [s for s in CONVERSATION_STARTERS if s not in self.used_starters]
        if not available:
            self.used_starters.clear()  # Reset if all used
            available = CONVERSATION_STARTERS
            
        starter = random.choice(available)
        self.used_starters.add(starter)
        return starter
    
    def get_topic_suggestion(self) -> str:
        """Get a topic suggestion that hasn't been used recently"""
        available = [t for t in TOPIC_SUGGESTIONS if t not in self.used_topics]
        if not available:
            self.used_topics.clear()  # Reset if all used
            available = TOPIC_SUGGESTIONS
            
        topic = random.choice(available)
        self.used_topics.add(topic)
        return topic
    
    def update_interaction(self):
        """Update the last interaction time"""
        self.last_interaction_time = time.time()

# =========================
# AI Services Manager
# =========================
class AIServices:
    def __init__(self, openai_api_key: str, groq_api_key: str, voice: str):
        # OpenAI for LLM
        self.openai_client = OpenAI(api_key=openai_api_key)
        
        # Groq for STT/TTS
        self.groq_client = Groq(api_key=groq_api_key)
        self.voice = voice
        
        # Figure out which Groq models exist for this key
        self.available_groq_models = self._list_groq_models_safe()
        
        self.stt_model = self._pick_first_available(PREFERRED_STT)
        self.tts_model = self._pick_first_available(PREFERRED_TTS)
        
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
        """Chat using OpenAI"""
        self.messages.append({"role": "user", "content": user_text})
        
        try:
            response = self.openai_client.chat.completions.create(
                model="gpt-4o-mini",  # You can change this to gpt-4 if you have access
                messages=self.messages,
                temperature=0.7,
                max_tokens=512,
            )
            reply = response.choices[0].message.content
            self.messages.append({"role": "assistant", "content": reply})
            return reply
        except Exception as e:
            return f"Sorry, I encountered an error: {str(e)}"
    
    def initiate_conversation(self, starter_text: str) -> str:
        """Start the conversation with a greeting"""
        self.messages.append({"role": "assistant", "content": starter_text})
        return starter_text
    
    def transcribe(self, wav_bytes: bytes, language: Optional[str] = None) -> str:
        """Transcribe using Groq STT"""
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
        """Text-to-speech using Groq TTS"""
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
# Main
# =========================
def main():
    parser = argparse.ArgumentParser(description="JARVIS Voice Assistant with System Commands")
    parser.add_argument("--voice", default=DEFAULT_TTS_VOICE, help="TTS voice name, e.g. Fritz-PlayAI / Amira-PlayAI")
    parser.add_argument("--lang", default="en", help="(optional) STT language hint, e.g. en / ar")
    parser.add_argument("--device", default=None, help="Optional input device index/name for sounddevice")
    parser.add_argument("--vad", type=int, default=VAD_AGGRESSIVENESS, help="VAD aggressiveness 0-3")
    parser.add_argument("--silence_ms", type=int, default=MAX_SILENCE_MS, help="Silence to end utterance")
    parser.add_argument("--min_ms", type=int, default=MIN_UTTERANCE_MS, help="Minimum utterance length (ms)")
    args = parser.parse_args()

    # Get API keys
    openai_api_key = os.environ.get("OPENAI_API_KEY")
    groq_api_key = os.environ.get("GROQ_API_KEY")
    
    if not openai_api_key:
        raise RuntimeError("OPENAI_API_KEY env var not set.")
    if not groq_api_key:
        raise RuntimeError("GROQ_API_KEY env var not set.")

    # Initialize components
    recorder = VADRecorder(
        sample_rate=SAMPLE_RATE,
        frame_ms=FRAME_DURATION_MS,
        aggressiveness=args.vad,
        max_silence_ms=args.silence_ms,
        min_utt_ms=args.min_ms,
        device=args.device
    )

    ai_services = AIServices(
        openai_api_key=openai_api_key,
        groq_api_key=groq_api_key,
        voice=args.voice
    )
    
    system_controller = create_system_controller()
    command_parser = CommandParser(system_controller)
    conv_manager = ConversationManager()

    print("\n🤖 JARVIS Voice Assistant with System Commands")
    print("=" * 50)
    print(f"🧠 LLM: OpenAI GPT-4o-mini")
    print(f"🎙️ STT: Groq {ai_services.stt_model}")
    print(f"🔊 TTS: Groq {ai_services.tts_model} (voice: {ai_services.voice})")
    print(f"⚙️ System Controller: Ubuntu Linux")
    print("=" * 50)

    print("\n🎙️ Starting JARVIS. Ctrl+C to quit.\n")
    
    # Start the conversation
    starter = conv_manager.get_conversation_starter()
    reply = ai_services.initiate_conversation(starter)
    
    print(f"🤖 JARVIS: {reply}")
    
    # TTS for initial greeting
    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            out_path = tmp.name
        ai_services.tts(reply, out_path)
        play_wav_file(out_path)
    except Exception as e:
        print(f"⚠️ TTS failed: {e}")
    
    recorder.start()
    conv_manager.conversation_started = True
    
    try:
        while True:
            print("\n🔔 Listening... (speak naturally)")
            
            # Listen for user input with timeout
            utt_pcm = recorder.record_utterance(timeout_sec=SILENCE_THRESHOLD)
            
            # If no input for a while, suggest a topic
            if not utt_pcm:
                topic = conv_manager.get_topic_suggestion()
                print(f"🤖 JARVIS: {topic}")
                
                try:
                    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                        out_path = tmp.name
                    ai_services.tts(topic, out_path)
                    play_wav_file(out_path)
                except Exception as e:
                    print(f"⚠️ TTS failed: {e}")
                
                continue

            # Transcribe user input
            print("📝 Processing...")
            wav_bytes = pcm16_bytes_to_wav_bytes(utt_pcm, SAMPLE_RATE)
            try:
                text = ai_services.transcribe(wav_bytes, language=args.lang).strip()
            except Exception as e:
                print(f"⚠️ STT failed: {e}")
                continue
                
            if not text:
                print("⚠️ Couldn't understand, try again.")
                continue
                
            print(f"👤 You: {text}")
            conv_manager.update_interaction()

            # Check for system commands first
            command_executed, command_result = command_parser.parse_and_execute(text)
            
            if command_executed:
                # Command was executed, include result in conversation
                print(f"⚙️ Command executed: {command_result}")
                combined_input = f"User said: '{text}' and I executed the command with result: {command_result}. Respond naturally acknowledging the action."
                
                print("🤖 Processing response...")
                try:
                    reply = ai_services.chat(combined_input)
                except Exception as e:
                    reply = f"I executed the command: {command_result}"
                    print(f"⚠️ LLM failed, using fallback: {e}")
            else:
                # No command, regular conversation
                suggest_topic = conv_manager.should_initiate_topic(text)
                
                print("🤖 Thinking...")
                try:
                    if suggest_topic:
                        topic_prompt = f"{text}\n\n[Assistant: I notice we might be running out of things to talk about. Feel free to suggest a new topic or I can bring something up!]"
                        reply = ai_services.chat(topic_prompt)
                    else:
                        reply = ai_services.chat(text)
                except Exception as e:
                    reply = "I'm having trouble processing that right now. Can you try again?"
                    print(f"⚠️ LLM failed: {e}")
                
            print(f"🤖 JARVIS: {reply}")

            # Text-to-speech
            print("🔊 Speaking...")
            try:
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                    out_path = tmp.name
                ai_services.tts(reply, out_path)
                play_wav_file(out_path)
            except Exception as e:
                print(f"⚠️ TTS failed: {e}")

    except KeyboardInterrupt:
        goodbye_msg = "It was great talking with you! See you next time!"
        print(f"\n🤖 JARVIS: {goodbye_msg}")
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                out_path = tmp.name
            ai_services.tts(goodbye_msg, out_path)
            play_wav_file(out_path)
        except:
            pass
        print("\n👋 Goodbye!")
    finally:
        recorder.stop()

if __name__ == "__main__":
    main()