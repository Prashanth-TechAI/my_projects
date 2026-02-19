from deepgram import DeepgramClient
import os


key = "test_key"
try:
    deepgram = DeepgramClient(api_key=key)
    print("Inspecting deepgram.listen.v('1')...")
    v1 = deepgram.listen.v("1")
    print("Dir of v1:", dir(v1))
    
    # Check for live/websocket attributes on the v1 object
    if hasattr(v1, 'live'):
        print("Found 'live' on v1")
    if hasattr(v1, 'websocket'):
        print("Found 'websocket' on v1")
    if hasattr(v1, 'asyncwebsocket'):
        print("Found 'asyncwebsocket' on v1")
        
except Exception as e:
    print(f"Error: {e}")
