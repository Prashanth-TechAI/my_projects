
import asyncio
import os
from deepgram import DeepgramClient, AsyncDeepgramClient

# Mock API Key for inspection (won't connect, just instantiated)
os.environ["DEEPGRAM_API_KEY"] = "test_key"

async def inspect():
    try:
        dg = AsyncDeepgramClient(api_key="test_key")
        v1 = dg.listen.v1
        print(f"Type of v1: {type(v1)}")
        print(f"Dir of v1: {dir(v1)}")
        
        if hasattr(v1, 'live'):
            print("v1.live exists")
        else:
             print("v1.live DOES NOT exist")
            
        if hasattr(listen_client, 'asyncwebsocket'):
            print("listen.asyncwebsocket exists")
        else:
             print("listen.asyncwebsocket DOES NOT exist")
             
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(inspect())
