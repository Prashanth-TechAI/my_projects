from deepgram import DeepgramClient
import os

key = "test_key"
try:
    deepgram = DeepgramClient(api_key=key)
    print("Inspecting deepgram.listen.v1...")
    v1_obj = deepgram.listen.v1
    print("Type of v1:", type(v1_obj))
    print("Dir of v1:", dir(v1_obj))
    
    if hasattr(v1_obj, 'live'):
        print("Found 'live'")
    if hasattr(v1_obj, 'websocket'):
         print("Found 'websocket'")
    if hasattr(v1_obj, 'asyncwebsocket'):
         print("Found 'asyncwebsocket'")

except Exception as e:
    print(f"Error: {e}")
