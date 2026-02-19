
try:
    from deepgram import LiveOptions, LiveTranscriptionEvents
    print("Imports successful")
except ImportError as e:
    print(f"Import failed: {e}")

from deepgram import DeepgramClient, DeepgramClientOptions, AsyncDeepgramClient
import asyncio

async def test_method_structure():
    dg = AsyncDeepgramClient("test")
    try:
        print(f"Has listen: {hasattr(dg, 'listen')}")
        if hasattr(dg, 'listen'):
            print(f"Has listen.asyncwebsocket: {hasattr(dg.listen, 'asyncwebsocket')}")
            print(f"Has listen.live: {hasattr(dg.listen, 'live')}")
    except Exception as e:
        print(f"Inspection failed: {e}")

asyncio.run(test_method_structure())
