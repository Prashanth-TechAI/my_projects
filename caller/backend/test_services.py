import sys
import os
import asyncio

# Add backend to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from services.deepgram_tts_service import DeepgramTTSService
from services.stt_service import STTService
from services.llm_service import LLMService


async def main():
    print("Testing imports and instantiation...")
    
    try:
        tts = DeepgramTTSService()
        print("✅ TTS Service Instantiated")
    except Exception as e:
        print(f"❌ TTS Service Failed: {e}")

    try:
        stt = STTService()
        print("✅ STT Service Instantiated")
    except Exception as e:
        print(f"❌ STT Service Failed: {e}")
        
    try:
        llm = LLMService()
        print("✅ LLM Service Instantiated")
        print(f"Token count check 'Hello': {llm._count_tokens('Hello')}")
    except Exception as e:
        print(f"❌ LLM Service Failed: {e}")

    print("\nDone.")

if __name__ == "__main__":
    asyncio.run(main())
