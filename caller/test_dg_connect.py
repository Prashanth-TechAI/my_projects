from deepgram import DeepgramClient
import os

key = "test_key"
try:
    deepgram = DeepgramClient(api_key=key)
    print("Calling deepgram.listen.v1.connect...")
    # Passing dummy args
    res = deepgram.listen.v1.connect(model="nova-2")
    print("Result:", res)
    print("Type:", type(res))
    print("Dir:", dir(res))

except Exception as e:
    print(f"Error: {e}")
