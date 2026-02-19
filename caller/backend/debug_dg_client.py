import asyncio
import os
from deepgram import AsyncDeepgramClient
from dotenv import load_dotenv

load_dotenv()

async def main():
    api_key = os.getenv("DEEPGRAM_API_KEY")
    if not api_key:
        print("No API Key")
        return

    client = AsyncDeepgramClient(api_key=api_key)
    listen = client.listen
    print(f"Listen Client Type: {type(listen)}")
    print(f"Listen Client Dir: {dir(listen)}")

    if hasattr(listen, "live"):
        print("Has 'live'")
    else:
        print("No 'live'")

    if hasattr(listen, "asynclive"):
        print("Has 'asynclive'")
    else:
        print("No 'asynclive'")
        
    if hasattr(listen, "websocket"):
        print("Has 'websocket'")
        
    if hasattr(listen, "asyncwebsocket"):
        print("Has 'asyncwebsocket'")

if __name__ == "__main__":
    asyncio.run(main())
