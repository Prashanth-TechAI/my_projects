import httpx
from config import settings
from utils.logging_utils import setup_logger

logger = setup_logger("DeepgramTTS")

class DeepgramTTSService:
    def __init__(self):
        self.api_key = settings.DEEPGRAM_API_KEY
        # Pre-calculate URL with encoding parameters to avoid string manip per call
        # Requesting linear16 24kHz to match typical frontend expectations or high quality
        self.url = f"{settings.TTS_URL}?model={settings.TTS_MODEL}&encoding=linear16&sample_rate=24000"
        self.headers = {
            "Authorization": f"Token {self.api_key}",
            "Content-Type": "application/json"
        }
        # Reuse client
        self.client = httpx.AsyncClient(timeout=10.0)

    async def generate_audio(self, text: str) -> bytes:
        try:
            payload = {"text": text}
            # Use the persistent client
            response = await self.client.post(self.url, headers=self.headers, json=payload)
            
            if response.status_code == 200:
                return response.content
            else:
                logger.error(f"Deepgram TTS Error: {response.status_code} - {response.text}")
                return b""
        except Exception as e:
            logger.error(f"Deepgram TTS Exception: {e}")
            return b""
            
    async def close(self):
        await self.client.aclose()
