from deepgram import DeepgramClient
import os

key = "test_key"
try:
    deepgram = DeepgramClient(api_key=key)
    print("Type of deepgram.listen:", type(deepgram.listen))
    print("Dir of deepgram.listen:", dir(deepgram.listen))
    
    # Check for likely candidates
    if hasattr(deepgram.listen, 'live'):
        print("Found 'live'")
        print("Dir of deepgram.listen.live:", dir(deepgram.listen.live))
        
    if hasattr(deepgram.listen, 'asyncwebsocket'):
        print("Found 'asyncwebsocket'")
        
    if hasattr(deepgram.listen, 'websocket'):
        print("Found 'websocket'")

except Exception as e:
    print(f"Error: {e}")
