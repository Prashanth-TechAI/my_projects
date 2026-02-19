import asyncio
import os
from deepgram import AsyncDeepgramClient
from dotenv import load_dotenv

load_dotenv()

async def main():
    api_key = os.getenv("DEEPGRAM_API_KEY")
    client = AsyncDeepgramClient(api_key=api_key)
    
    # Mock options
    options = {
        "model": "nova-2",
        "smart_format": True,
        "interim_results": True, 
        "encoding": "linear16", 
        "channels": 1,
        "sample_rate": 16000, 
    }
    
    print("Connecting...")
    try:
        # Simulate what we do in live_transcriber
        manager = client.listen.v1.connect(**options)
        connection = await manager.__aenter__()
        
        print(f"Connection Type: {type(connection)}")
        print(f"Connection Dir: {dir(connection)}")
        
        if hasattr(connection, "send"):
            print("Has 'send'")
        else:
            print("No 'send'")
            
        if hasattr(connection, "keep_alive"):
            print("Has 'keep_alive'")
        else:
            print("No 'keep_alive'")

        await manager.__aexit__(None, None, None)
        print("Closed.")
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(main())
