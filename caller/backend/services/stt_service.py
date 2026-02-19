import httpx
from config import settings
from utils.logging_utils import setup_logger

logger = setup_logger("STTService")

class STTService:
    def __init__(self):
        self.deepgram_api_key = settings.DEEPGRAM_API_KEY
        self.client = httpx.AsyncClient(timeout=10.0)

    async def transcribe(self, audio_data: bytes) -> str | None:
        """
        Transcribes audio data using Deepgram.
        Returns transcript string or None if failed.
        """
        if not self.deepgram_api_key:
            logger.error("Deepgram API Key missing")
            return None

        try:
            url = f"https://api.deepgram.com/v1/listen?smart_format=true&model={settings.DEEPGRAM_MODEL}&language={settings.DEEPGRAM_LANGUAGE}"
            headers = {
                "Authorization": f"Token {self.deepgram_api_key}",
                "Content-Type": "audio/webm"  # Assuming WebM from frontend
            }
            
            response = await self.client.post(url, headers=headers, content=audio_data)
            
            if response.status_code != 200:
                logger.error(f"Deepgram STT Error: {response.status_code} - {response.text}")
                return None
                
            data = response.json()
            # Navigate safety
            if 'results' in data and 'channels' in data['results']:
                transcript = data['results']['channels'][0]['alternatives'][0]['transcript']
                return transcript
                
            return None
            
        except Exception as e:
            logger.error(f"Deepgram STT failed: {e}")
            return None

    async def close(self):
        await self.client.aclose()
