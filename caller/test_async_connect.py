from deepgram import AsyncDeepgramClient
import asyncio
import os

key = "test_key"
async def main():
    try:
        dg = AsyncDeepgramClient(api_key=key)
        async with dg.listen.v1.connect(model="nova-2") as connection:
            print("Yielded Result:", connection)
            print("Type:", type(connection))
            print("Dir:", dir(connection))
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(main())
