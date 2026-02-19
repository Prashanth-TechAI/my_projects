
import deepgram
import inspect

print(f"Deepgram content: {dir(deepgram)}")

try:
    from deepgram import DeepgramClient
    print("Found DeepgramClient")
    dg = DeepgramClient()
    print(f"DeepgramClient dir: {dir(dg)}")
    if hasattr(dg, 'listen'):
         print(f"listen dir: {dir(dg.listen)}")
         if hasattr(dg.listen, 'asyncwebsocket'):
             print(f"asyncwebsocket dir: {dir(dg.listen.asyncwebsocket)}")
except Exception as e:
    print(f"DeepgramClient Error: {e}")

try:
    import deepgram.clients
    print(f"deepgram.clients: {dir(deepgram.clients)}")
except ImportError:
    print("deepgram.clients import failed")

