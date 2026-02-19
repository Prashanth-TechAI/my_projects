import asyncio
from deepgram import AsyncDeepgramClient
from deepgram.listen.v1.types.listen_v1keep_alive import ListenV1KeepAlive
import json
from config import settings
from utils.logging_utils import setup_logger

logger = setup_logger("LiveTranscriber")

class LiveTranscriber:
    def __init__(self, on_message_callback: callable):
        self.on_message_callback = on_message_callback
        self.dg_client = AsyncDeepgramClient(api_key=settings.DEEPGRAM_API_KEY)
        self.dg_connection = None
        self.keep_alive_task = None
        self.listen_task = None
        self._manager = None
        self._connecting_lock = asyncio.Lock()
        self._stopping = False

    async def connect(self):
        # Guard against concurrent connects
        async with self._connecting_lock:
            if self.dg_connection:
                return True
            return await self._connect_inner()

    async def _connect_inner(self):
        try:
            # Import inside to avoid issues if not found during class init
            from deepgram.core import EventType

            # Deepgram SDK v5 pattern found in working inspection
            options = {
                "model": settings.DEEPGRAM_MODEL,
                "language": settings.DEEPGRAM_LANGUAGE,
                "smart_format": True,
                "interim_results": True,
            }

            logger.debug(f"Deepgram Connect Options: {options}")
            # Use the v1 client which was used in the previous (partially working) state
            self._manager = self.dg_client.listen.v1.connect(**options)

            logger.debug("Calling __aenter__ on Deepgram manager...")
            self.dg_connection = await self._manager.__aenter__()
            logger.debug("Returned from __aenter__, connection established.")

            # Bind events using EventType
            self.dg_connection.on(EventType.MESSAGE, self._on_message)
            self.dg_connection.on(EventType.ERROR, self.on_error)
            self.dg_connection.on(EventType.CLOSE, self.on_close)

            logger.info("Deepgram Live Connection Started")
            
            # Start listener loop
            self.listen_task = asyncio.create_task(self.dg_connection.start_listening())
            
            # Start REAL KeepAlive
            self.keep_alive_task = asyncio.create_task(self._keep_alive())
            return True

        except Exception as e:
            logger.error(f"Deepgram Connection Error: {e}")
            self.dg_connection = None
            return False

    async def _keep_alive(self):
        try:
            while True:
                await asyncio.sleep(5) # Send every 5s
                # FIX: Actually send data to keep connection open
                if self.dg_connection:
                    # Use the correct SDK method and model for KeepAlive
                    await self.dg_connection.send_keep_alive(ListenV1KeepAlive(type="KeepAlive"))
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.error(f"KeepAlive Error: {e}")

    async def send_audio(self, audio_data: bytes):
        if not self.dg_connection:
            await self.connect()

        if self.dg_connection:
            try:
                # Log header
                # logger.debug(f"Sending {len(audio_data)} bytes. Header: {audio_data[:4].hex()}")
                await self.dg_connection.send_media(audio_data) 
            except Exception as e:
                logger.error(f"Error sending audio to Deepgram: {e}")
        else:
            logger.warning("Deepgram connection not active, dropping audio")

    async def _on_message(self, result, **kwargs):
        # logger.debug(f"Deepgram Message Received: {result}")
        if self.on_message_callback:
            await self.on_message_callback(result, **kwargs)

    async def on_error(self, error, **kwargs):
        logger.error(f"Deepgram Error: {error}")

    async def on_close(self, _data=None, **kwargs):
        logger.info("Deepgram Connection Closed")
        self.dg_connection = None
        # Attempt auto-reconnect unless we are shutting down
        if not self._stopping:
            logger.info("Attempting Deepgram reconnect after close...")
            await self.connect()

    async def stop(self):
        self._stopping = True
        if self.keep_alive_task:
            self.keep_alive_task.cancel()
        if self.listen_task:
            self.listen_task.cancel()
            
        if self._manager:
            await self._manager.__aexit__(None, None, None)
            self._manager = None
            self.dg_connection = None
            logger.info("Deepgram Connection Closed")
        self._stopping = False
