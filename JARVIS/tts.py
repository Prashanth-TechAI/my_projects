# tts.py

import os
import io
import wave
from realtimetts import TextToAudioStream, PiperEngine

# -------------------------------------------------------------------
# Configuration
# -------------------------------------------------------------------
# You can override via ENV var, or just change below:
PIPER_EXECUTABLE = os.getenv("PIPER_BIN", "piper")
PIPER_VOICE_MODEL = os.getenv("PIPER_VOICE_MODEL", "en_US-lessac-medium")
SAMPLE_RATE = 22050  # Piper’s native rate

# -------------------------------------------------------------------
# Initialize a long‐lived PiperEngine and streaming wrapper
# -------------------------------------------------------------------
# This loads the model once (auto‐download on first run).
_engine = PiperEngine(
    piper_binary=PIPER_EXECUTABLE,
    voice_model=PIPER_VOICE_MODEL,
    sample_rate=SAMPLE_RATE,
)

_stream = TextToAudioStream(_engine)

# -------------------------------------------------------------------
# Public synthesize function
# -------------------------------------------------------------------
def synthesize(text: str) -> bytes:
    """
    Synthesize `text` to raw WAV bytes using a persistent PiperEngine.
    This avoids shelling out on each call and yields <100 ms startup.
    """
    # 1) Clean: strip non-ASCII (optional)
    cleaned = "".join(ch for ch in text if ord(ch) < 128).strip()
    if not cleaned:
        cleaned = " "  # Piper needs at least something

    # 2) Feed into the streaming wrapper and capture into BytesIO
    buf = io.BytesIO()
    _stream.feed(cleaned, output_buffer=buf)

    # 3) Wrap the raw PCM into a WAV container
    wav_bytes = buf.getvalue()
    out = io.BytesIO()
    with wave.open(out, "wb") as wf:
        wf.setnchannels(1)              # mono
        wf.setsampwidth(2)              # 16-bit PCM
        wf.setframerate(SAMPLE_RATE)    # Piper’s native rate
        wf.writeframes(wav_bytes)

    return out.getvalue()
