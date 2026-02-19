from deepgram import DeepgramClient
import os

key = "test_key"

print("--- Testing Positional ---")
try:
    d = DeepgramClient(key)
    print("Success with positional arg")
except Exception as e:
    print(f"Failed positional: {e}")

print("\n--- Testing Kwarg 'api_key' ---")
try:
    d = DeepgramClient(api_key=key)
    print("Success with api_key kwarg")
except Exception as e:
    print(f"Failed api_key kwarg: {e}")

print("\n--- Testing No Args (Env Var) ---")
try:
    os.environ["DEEPGRAM_API_KEY"] = key
    d = DeepgramClient()
    print("Success with no args")
except Exception as e:
    print(f"Failed no args: {e}")
