import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

class TTSService:
    def __init__(self):
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        self.model = "tts-1"
        self.voice = "alloy"

    async def generate_audio(self, text: str) -> bytes:
        try:
            response = self.client.audio.speech.create(
                model=self.model,
                voice=self.voice,
                input=text
            )
            return response.content
        except Exception as e:
            print(f"TTS Error: {e}")
            return b""
