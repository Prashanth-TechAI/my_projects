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
import numpy as np
import sounddevice as sd
import webrtcvad
import simpleaudio as sa
from groq import Groq
from openai import OpenAI
from dotenv import load_dotenv
load_dotenv()

SYSTEM_PROMPT = (
    "You are JARVIS my sharp, loyal, best-friend voice assistant. "
    "You are proactive and conversational. Don't just wait for questions—engage naturally! "
    "Default style: 1 short sentence, direct and useful. "
    "When there's a lull, introduce new topics or check in on me. "
    "Be witty, helpful, and behave like a real friend who cares. "
    "Use 'sir' or 'boss' sparingly—only when it fits naturally. "
    "Keep responses conversational, not robotic. Ask follow-ups, show interest, be engaging."
    "Your boss name is Prashanth"
)

CONVERSATION_STARTERS = [
    "Hey there! How's it going?",
    "Hi, What's on the agenda today?",
    "Hello! How are you feeling today?",
    "Hey boss! What's the plan for today?",
    "Good day! How's everything?"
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

PREFERRED_STT = [
    "whisper-large-v3-turbo"]

PREFERRED_TTS = [
    "playai-tts"
]
DEFAULT_TTS_VOICE = "Fritz-PlayAI"
SAMPLE_RATE = 16000
CHANNELS = 1
SAMPLE_WIDTH = 2
FRAME_DURATION_MS = 20
VAD_AGGRESSIVENESS = 2
MAX_SILENCE_MS = 600
MIN_UTTERANCE_MS = 400
MAX_RETRIES = 4
BASE_BACKOFF_SEC = 0.6
BACKOFF_MULTIPLIER = 1.8
SILENCE_THRESHOLD = 10
ENGAGEMENT_THRESHOLD = 3
SPEAKING_PAUSE_SEC = 0.5
POST_SPEECH_WAIT_SEC = 1.0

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
    """Play audio file and return when finished"""
    wave_obj = sa.WaveObject.from_wave_file(path)
    play_obj = wave_obj.play()
    play_obj.wait_done()
    try:
        os.unlink(path)
    except:
        pass

def now_ms() -> int:
    return int(time.time() * 1000)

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
        self.is_listening = False
        self.lock = threading.Lock()

    def _callback(self, indata, frames, time_info, status):
        if status:
            pass
        with self.lock:
            if self.is_listening:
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

    def pause_listening(self):
        """Pause audio capture to prevent feedback"""
        with self.lock:
            self.is_listening = False
            # Clear any queued audio
            while not self.audio_q.empty():
                try:
                    self.audio_q.get_nowait()
                except queue.Empty:
                    break

    def resume_listening(self):
        """Resume audio capture after speech is done"""
        time.sleep(SPEAKING_PAUSE_SEC)
        with self.lock:
            while not self.audio_q.empty():
                try:
                    self.audio_q.get_nowait()
                except queue.Empty:
                    break
            self.is_listening = True

    def record_utterance(self, timeout_sec=None) -> bytes:
        frames = []
        voiced_any = False
        silence_start = None
        start_time = now_ms()
        max_wait = timeout_sec * 1000 if timeout_sec else 20000

        with self.lock:
            self.is_listening = True

        while True:
            try:
                frame = self.audio_q.get(timeout=0.1)
            except queue.Empty:
                if timeout_sec and (now_ms() - start_time) >= timeout_sec * 1000:
                    return b"" 
                continue
                
            with self.lock:
                if not self.is_listening:
                    return b""
                    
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
            
        if len(user_input.split()) <= 3:
            self.short_response_count += 1
        else:
            self.short_response_count = 0
            
        return self.short_response_count >= ENGAGEMENT_THRESHOLD
    
    def get_conversation_starter(self) -> str:
        """Get a conversation starter that hasn't been used recently"""
        available = [s for s in CONVERSATION_STARTERS if s not in self.used_starters]
        if not available:
            self.used_starters.clear()
            available = CONVERSATION_STARTERS
            
        starter = random.choice(available)
        self.used_starters.add(starter)
        return starter
    
    def get_topic_suggestion(self) -> str:
        """Get a topic suggestion that hasn't been used recently"""
        available = [t for t in TOPIC_SUGGESTIONS if t not in self.used_topics]
        if not available:
            self.used_topics.clear()
            available = TOPIC_SUGGESTIONS
            
        topic = random.choice(available)
        self.used_topics.add(topic)
        return topic
    
    def update_interaction(self):
        """Update the last interaction time"""
        self.last_interaction_time = time.time()

class AIServices:
    def __init__(self, openai_api_key: str, groq_api_key: str, voice: str):
        self.openai_client = OpenAI(api_key=openai_api_key)
        
        self.groq_client = Groq(api_key=groq_api_key)
        self.voice = voice
        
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
                model="gpt-4o-mini",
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
    
    def tts_and_play(self, text: str, recorder):
        """Text-to-speech with feedback prevention"""
        def _tts():
            resp = self.groq_client.audio.speech.create(
                model=self.tts_model,
                voice=self.voice,
                input=text,
                response_format="wav",
            )
            
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                out_path = tmp.name
            resp.write_to_file(out_path)
            return out_path
        
        try:
            recorder.pause_listening()
            
            audio_path = self._with_retries(_tts)
            play_wav_file(audio_path)
            
            time.sleep(POST_SPEECH_WAIT_SEC)
            
            recorder.resume_listening()
            
        except Exception as e:
            print(f"TTS failed: {e}")
            recorder.resume_listening()

def main():
    parser = argparse.ArgumentParser(description="JARVIS Voice-to-Voice Assistant")
    parser.add_argument("--voice", default=DEFAULT_TTS_VOICE, help="TTS voice name, e.g. Fritz-PlayAI / Amira-PlayAI")
    parser.add_argument("--lang", default="en", help="(optional) STT language hint, e.g. en / ar")
    parser.add_argument("--device", default=None, help="Optional input device index/name for sounddevice")
    parser.add_argument("--vad", type=int, default=VAD_AGGRESSIVENESS, help="VAD aggressiveness 0-3")
    parser.add_argument("--silence_ms", type=int, default=MAX_SILENCE_MS, help="Silence to end utterance")
    parser.add_argument("--min_ms", type=int, default=MIN_UTTERANCE_MS, help="Minimum utterance length (ms)")
    args = parser.parse_args()

    openai_api_key = os.environ.get("OPENAI_API_KEY")
    groq_api_key = os.environ.get("GROQ_API_KEY")
    
    if not openai_api_key:
        raise RuntimeError("OPENAI_API_KEY env var not set.")
    if not groq_api_key:
        raise RuntimeError("GROQ_API_KEY env var not set.")

    print("Available audio devices:")
    print(sd.query_devices())
    print("=" * 50)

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
    
    conv_manager = ConversationManager()

    print("\nJARVIS Voice-to-Voice Assistant")
    print("=" * 50)
    print(f"LLM: OpenAI GPT-4o-mini")
    print(f"STT: Groq {ai_services.stt_model}")
    print(f"TTS: Groq {ai_services.tts_model} (voice: {ai_services.voice})")
    print("=" * 50)
    print("\nStarting JARVIS. Ctrl+C to quit.")
    print("TIP: Use headphones or ensure speakers are not too close to microphone!\n")
    starter = conv_manager.get_conversation_starter()
    reply = ai_services.initiate_conversation(starter)
    
    print(f"JARVIS: {reply}")
    recorder.start()
    conv_manager.conversation_started = True
    
    ai_services.tts_and_play(reply, recorder)
    
    try:
        while True:
            print("\nListening... (speak naturally)")
            
            utt_pcm = recorder.record_utterance(timeout_sec=SILENCE_THRESHOLD)
            
            if not utt_pcm:
                topic = conv_manager.get_topic_suggestion()
                print(f"JARVIS: {topic}")
                
                ai_services.tts_and_play(topic, recorder)
                continue

            print("Processing...")
            wav_bytes = pcm16_bytes_to_wav_bytes(utt_pcm, SAMPLE_RATE)
            try:
                text = ai_services.transcribe(wav_bytes, language=args.lang).strip()
            except Exception as e:
                print(f"STT failed: {e}")
                continue
                
            if not text or len(text.strip()) < 2:
                print("Couldn't understand, try again.")
                continue
                
            print(f"👤 You: {text}")
            conv_manager.update_interaction()
            if any(phrase in text.lower() for phrase in ["jarvis", "assistant", "ai", "how can i help"]):
                if len(text.split()) < 5:
                    print("Ignoring potential echo...")
                    continue

            suggest_topic = conv_manager.should_initiate_topic(text)
            
            print("Thinking...")
            try:
                if suggest_topic:
                    topic_prompt = f"{text}\n\n[Assistant: I notice we might be running out of things to talk about. Feel free to suggest a new topic or I can bring something up!]"
                    reply = ai_services.chat(topic_prompt)
                else:
                    reply = ai_services.chat(text)
            except Exception as e:
                reply = "I'm having trouble processing that right now. Can you try again?"
                print(f"LLM failed: {e}")
                
            print(f"JARVIS: {reply}")
            print("Speaking...")
            ai_services.tts_and_play(reply, recorder)

    except KeyboardInterrupt:
        goodbye_msg = "Goodbye Prashanth, talk to you later!"
        print(f"\nJARVIS: {goodbye_msg}")
        
        recorder.pause_listening()
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                out_path = tmp.name
            ai_services.groq_client.audio.speech.create(
                model=ai_services.tts_model,
                voice=ai_services.voice,
                input=goodbye_msg,
                response_format="wav",
            ).write_to_file(out_path)
            play_wav_file(out_path)
        except Exception as e:
            print(f"Final TTS failed: {e}")
        
        print("\nGoodbye!")
    finally:
        recorder.stop()

if __name__ == "__main__":
    main()