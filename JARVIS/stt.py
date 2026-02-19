import io
import wave
import json
from vosk import Model, KaldiRecognizer

_model = None

def init_stt(model_path: str = "models/vosk-model-small-en-us-0.15"):
    """
    Load the VOSK model once at startup.
    """
    global _model
    if _model is None:
        _model = Model(model_path)

def transcribe(wav_bytes: bytes, sample_rate: int = 16000) -> str:
    """
    In-memory WAV transcription via VOSK.
    """
    if _model is None:
        raise RuntimeError("STT engine not initialized; call init_stt() first")
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        rec = KaldiRecognizer(_model, sample_rate)
        rec.SetWords(False)
        texts = []
        while True:
            data = wf.readframes(4000)
            if not data:
                break
            if rec.AcceptWaveform(data):
                texts.append(json.loads(rec.Result()).get("text", ""))
        # final fragment
        texts.append(json.loads(rec.FinalResult()).get("text", ""))
    return " ".join(t for t in texts if t).strip()
