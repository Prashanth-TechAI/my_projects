from deepgram import AsyncDeepgramClient
import asyncio
import os

key = "test_key"
async def main():
    try:
        deepgram = AsyncDeepgramClient(api_key=key)
        print("Async Client Type:", type(deepgram))
        print("Async Listen Type:", type(deepgram.listen))
        print("Async Listen Dir:", dir(deepgram.listen))
        
        # Check if v('1') works here
        if hasattr(deepgram.listen, 'asyncwebsocket'):
             print("Found asyncwebsocket on AsyncClient.listen")
        
        if hasattr(deepgram.listen, 'live'):
             print("Found live on AsyncClient.listen")
             
        v1 = deepgram.listen.v1
        print("Async v1 Dir:", dir(v1))
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(main())
