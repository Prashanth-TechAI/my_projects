
import asyncio
import os
import sys

# Add project root to path
sys.path.append(os.getcwd())

from config import settings
from deepgram import AsyncDeepgramClient

async def test_connect():
    print("Testing Deepgram Connection...")
    try:
        # Mimic live_transcriber logic
        dg_client = AsyncDeepgramClient(api_key=settings.DEEPGRAM_API_KEY)
        
        options = {
            "model": settings.DEEPGRAM_MODEL,
            "language": settings.DEEPGRAM_LANGUAGE,
            "smart_format": True,
            "interim_results": True,
        }
        
        print(f"Connecting with options: {options}")
        
        # Exact path we chose
        manager = dg_client.listen.v1.connect(**options)
        print("Manager created, entering context...")
        
        dg_connection = await manager.__aenter__()
        
        print("Context entered. Connection established!")
        
        # Test Event Reception
        async def on_metadata(metadata, **kwargs):
            print(f">>> RECEIVED METADATA: {metadata}")
            
        async def on_message(result, **kwargs):
            print(f">>> RECEIVED TRANSCRIPT: {result}")
            
        async def on_error(error, **kwargs):
             print(f">>> RECEIVED ERROR: {error}")

        # Bind Handlers
        if hasattr(dg_connection, 'on'):
            print("Binding event handlers...")
            dg_connection.on("Metadata", on_metadata)
            dg_connection.on("Results", on_message)
            dg_connection.on("Transcript", on_message)
            dg_connection.on("Error", on_error)
        else:
            print("WARNING: 'on' method not found on connection object!")

        # Check if we need to start listening manually
        if hasattr(dg_connection, 'start_listening'):
             print("Found 'start_listening' method. Starting it as a background task...")
             asyncio.create_task(dg_connection.start_listening())
        else:
             print("No start_listening method found.")

        # Test KeepAlive send
        if hasattr(dg_connection, '_send'):
             print("Trying _send for KeepAlive...")
             await dg_connection._send('{"type": "KeepAlive"}')
        
        print("Waiting 10 seconds for events...")
        await asyncio.sleep(10)
        
        print("Closing connection...")
        await manager.__aexit__(None, None, None)
        print("Connection closed successfully.")
        
    except Exception as e:
        print(f"CONNECTION FAILED: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_connect())
