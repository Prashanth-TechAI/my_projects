#!/usr/bin/env python3
import io
import os
import time
import asyncio
import numpy as np
from fastapi import FastAPI, File, UploadFile, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from openai import OpenAI, OpenAIError
from pydantic import BaseModel, Field

from stt import init_stt, transcribe
from tts import synthesize
from recorder import Recorder, calibrate_noise

# ─── Request/Response models ───────────────────────────────
class ChatRequest(BaseModel):
    text: str = Field(..., example="Hello Friday, how are you?")

class ChatResponse(BaseModel):
    reply: str = Field(..., example="Hi there! I'm doing great.")

# ─── Config & Initialization ───────────────────────────────
load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
MODEL_NAME     = os.getenv("MODEL_NAME", "gpt-4")
SAMPLE_RATE    = 16000  # Hz

if not OPENAI_API_KEY:
    raise RuntimeError("🔑 Set OPENAI_API_KEY in .env")

openai = OpenAI(api_key=OPENAI_API_KEY)

# Initialize VOSK STT
init_stt("models/vosk-model-small-en-us-0.15")

# System prompt
history = [{
    "role": "system",
    "content": (
        "You are FRIDAY, a concise, friendly female AI assistant dedicated exclusively to serving your boss. "
        "Keep answers simple, very short (two lines max), to the point in simple English, and pepper them with jovial humor."
    )
}]

app = FastAPI(title="FRIDAY Voice Assistant")

# Mic recorder (for /record/start & /record/stop)
_recorder = Recorder(
    threshold=calibrate_noise(duration=1, sample_rate=SAMPLE_RATE),
    sample_rate=SAMPLE_RATE
)

# ─── Recording Endpoints ───────────────────────────────────
@app.post("/record/start")
async def record_start():
    try:
        _recorder.start()
    except Exception as e:
        raise HTTPException(500, f"Recorder start failed: {e}")
    return {"status": "recording started"}

@app.post("/record/stop")
async def record_stop(background_tasks: BackgroundTasks):
    try:
        _recorder.stop()
    except Exception as e:
        raise HTTPException(500, f"Recorder stop failed: {e}")
    background_tasks.add_task(_process_recorded)
    return {"status": "recording stopped"}

def _process_recorded():
    frames = []
    while not _recorder.q.empty():
        frames.append(_recorder.q.get())
    if not frames:
        return
    audio = np.concatenate(frames).astype(np.int16)
    wav_bytes = io.BytesIO()
    import soundfile as sf
    sf.write(wav_bytes, audio, SAMPLE_RATE, format="WAV")

    try:
        text = transcribe(wav_bytes.getvalue(), SAMPLE_RATE)
        print(f"[REC TRANSCRIBE] {text}", flush=True)
    except Exception as e:
        print(f"[REC PROCESS ERROR] {e}", flush=True)

    _recorder.buf.clear()
    _recorder.silence_frames = 0

# ─── File‐based Endpoints ──────────────────────────────────
@app.post("/transcribe")
async def api_transcribe(file: UploadFile = File(...)):
    if not file.content_type.startswith("audio/"):
        raise HTTPException(400, "Expected audio file")
    wav = await file.read()
    start = time.perf_counter()
    try:
        text = await asyncio.to_thread(transcribe, wav, SAMPLE_RATE)
    except Exception as e:
        raise HTTPException(500, f"STT error: {e}")
    print(f"[STT] api_transcribe took {time.perf_counter() - start:.3f}s", flush=True)
    return {"text": text}

@app.post("/chat", response_model=ChatResponse)
async def api_chat(req: ChatRequest):
    user_text = req.text.strip()
    if not user_text:
        raise HTTPException(400, "Missing 'text'")
    history.append({"role": "user", "content": user_text})

    start = time.perf_counter()
    try:
        resp = openai.chat.completions.create(
            model=MODEL_NAME, messages=history, temperature=0.7, max_tokens=150
        )
        reply = resp.choices[0].message.content.strip()
    except OpenAIError as e:
        raise HTTPException(500, f"LLM error: {e}")
    print(f"[LLM] api_chat took {time.perf_counter() - start:.3f}s", flush=True)

    history.append({"role": "assistant", "content": reply})
    if len(history) > 20:
        del history[:-20]

    return {"reply": reply}

@app.post("/speak")
async def api_speak(req: ChatRequest):
    text = req.text.strip()
    if not text:
        raise HTTPException(400, "Missing 'text'")
    start = time.perf_counter()
    try:
        wav = await asyncio.to_thread(synthesize, text)
    except Exception as e:
        raise HTTPException(500, f"TTS error: {e}")
    print(f"[TTS] api_speak took {time.perf_counter() - start:.3f}s", flush=True)
    return StreamingResponse(io.BytesIO(wav), media_type="audio/wav")

# ─── Voice‐Chat via File Upload ────────────────────────────
@app.post("/voice_chat")
async def voice_chat(file: UploadFile = File(...)):
    if not file.content_type.startswith("audio/"):
        raise HTTPException(400, "Please upload an audio file")
    wav_bytes = await file.read()

    # 1) STT
    stt_start = time.perf_counter()
    try:
        user_text = await asyncio.to_thread(transcribe, wav_bytes, SAMPLE_RATE)
    except Exception as e:
        raise HTTPException(500, f"STT failed: {e}")
    print(f"[STT] voice_chat took {time.perf_counter() - stt_start:.3f}s  -> \"{user_text}\"", flush=True)

    # 2) LLM
    history.append({"role": "user", "content": user_text})
    llm_start = time.perf_counter()
    try:
        resp = openai.chat.completions.create(
            model=MODEL_NAME, messages=history, temperature=0.7, max_tokens=150
        )
        reply_text = resp.choices[0].message.content.strip()
    except OpenAIError as e:
        raise HTTPException(500, f"LLM error: {e}")
    print(f"[LLM] voice_chat took {time.perf_counter() - llm_start:.3f}s  -> \"{reply_text}\"", flush=True)

    history.append({"role": "assistant", "content": reply_text})
    if len(history) > 20:
        del history[:-20]

    # 3) TTS
    tts_start = time.perf_counter()
    try:
        wav_out = await asyncio.to_thread(synthesize, reply_text)
    except Exception as e:
        raise HTTPException(500, f"TTS failed: {e}")
    print(f"[TTS] voice_chat took {time.perf_counter() - tts_start:.3f}s  -> {len(wav_out)} bytes", flush=True)

    return StreamingResponse(io.BytesIO(wav_out), media_type="audio/wav")

# ─── New: Chat → LLM → TTS Endpoint ────────────────────────
@app.post("/chat_speak")
async def chat_speak(req: ChatRequest):
    """
    Take text, send it to the LLM, then synthesize the reply and stream back audio.
    """
    user_text = req.text.strip()
    if not user_text:
        raise HTTPException(400, "Missing 'text'")

    # 1) LLM
    llm_start = time.perf_counter()
    try:
        resp = openai.chat.completions.create(
            model=MODEL_NAME, messages=history + [{"role":"user","content":user_text}],
            temperature=0.7, max_tokens=150
        )
        reply_text = resp.choices[0].message.content.strip()
    except OpenAIError as e:
        raise HTTPException(500, f"LLM error: {e}")
    llm_time = time.perf_counter() - llm_start
    print(f"[LLM] chat_speak took {llm_time:.3f}s  -> \"{reply_text}\"", flush=True)

    # maintain history
    history.append({"role": "user", "content": user_text})
    history.append({"role": "assistant", "content": reply_text})
    if len(history) > 20:
        del history[:-20]

    # 2) TTS
    tts_start = time.perf_counter()
    try:
        wav = await asyncio.to_thread(synthesize, reply_text)
    except Exception as e:
        raise HTTPException(500, f"TTS failed: {e}")
    tts_time = time.perf_counter() - tts_start
    print(f"[TTS] chat_speak took {tts_time:.3f}s  -> {len(wav)} bytes", flush=True)

    return StreamingResponse(io.BytesIO(wav), media_type="audio/wav")

# ─── Static & CORS ─────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount(
    "/",
    StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static"), html=True),
    name="static"
)
