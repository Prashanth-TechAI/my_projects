from deepgram import DeepgramClient
import os

key = "test_key"
try:
    deepgram = DeepgramClient(api_key=key)
    print("Trying deepgram.listen.live...")
    try:
        live = deepgram.listen.live
        print("Found deepgram.listen.live:", live)
        print("Dir:", dir(live))
        
        v1 = live.v("1")
        print("Found v1:", v1)
    except AttributeError as e:
        print(f"Failed deepgram.listen.live: {e}")

    print("\nTrying deepgram.listen.asynclive...")
    try:
        al = deepgram.listen.asynclive
        print("Found asynclive:", al)
    except AttributeError as e:
        print(f"Failed asynclive: {e}")

    print("\nTrying deepgram.listen.websocket...")
    try:
        ws = deepgram.listen.websocket
        print("Found websocket:", ws)
    except AttributeError as e:
        print(f"Failed websocket: {e}")

except Exception as e:
    print(f"Error: {e}")
