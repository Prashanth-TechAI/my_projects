import asyncio
import json
import base64
import re
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse, Connect, Stream

from services.llm_service import LLMService
from services.deepgram_tts_service import DeepgramTTSService
from services.live_transcriber import LiveTranscriber
from utils.usage_tracker import UsageTracker
from utils.logging_utils import setup_logger
from config import settings

logger = setup_logger("Main")

app = FastAPI(title="HomeLead Outbound Voice Agent")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

twilio_client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN) 

llm_service = LLMService()

@app.post("/call")
async def start_call():
    """Endpoint to initiate an outbound call to the static target number"""
    to_number = settings.TARGET_PHONE_NUMBER
    
    if not to_number or to_number == "+1234567890":
        return {"error": "TARGET_PHONE_NUMBER not properly configured in .env"}
    
    try:
        domain = settings.DOMAIN.replace("https://", "").replace("http://", "")
        call = twilio_client.calls.create(
            from_=settings.TWILIO_PHONE_NUMBER,
            to=to_number,
            url=f"https://{domain}/twilio-webhook"
        )
        logger.info(f"Initiated call to {to_number}: {call.sid}")
        return {"status": "success", "call_sid": call.sid}
    except Exception as e:
        logger.error(f"Failed to initiate call: {e}")
        return {"status": "error", "message": str(e)}

@app.post("/twilio-webhook")
async def twilio_webhook(request: Request):
    domain = settings.DOMAIN.replace("https://", "").replace("http://", "")
    response = VoiceResponse()
    connect = Connect()
    connect.stream(url=f"wss://{domain}/ws")
    response.append(connect)
    print(connect)
    return Response(content=str(response), media_type="application/xml")


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    conn_id = id(websocket)
    logger.info(f"[{conn_id}] Twilio WebSocket connected")
    
    stream_sid = None
    conversation_history = []
    tracker = UsageTracker()
    history_lock = asyncio.Lock()
    


    tts_service = DeepgramTTSService()
    active_ai_task = None 
    barge_in_enabled = False 
    
    async def clear_audio_state():
        nonlocal active_ai_task
        await tts_service.clear()
        
    
        if active_ai_task and not active_ai_task.done():
            logger.info(f"[{conn_id}] Interruption: Cancelling AI task")
            active_ai_task.cancel()
            try:
                await active_ai_task
            except asyncio.CancelledError:
                pass
            active_ai_task = None
        
        if stream_sid:
            await websocket.send_json({
                "event": "clear",
                "streamSid": stream_sid
            })

    async def forward_tts_audio(audio_chunks: bytes):
        try:
            if stream_sid:
                payload = base64.b64encode(audio_chunks).decode("utf-8")
                await websocket.send_json({
                    "event": "media",
                    "streamSid": stream_sid,
                    "media": {"payload": payload}
                })
        except Exception as e:
            logger.error(f"Error forwarding TTS to Twilio: {e}")

    await tts_service.connect(on_audio_callback=forward_tts_audio)

    async def process_llm_response(user_text):
        nonlocal active_ai_task
        logger.info(f"Starting LLM response for: '{user_text}'")
        full_ai_response = ""
        current_sentence = ""
        
        try:
            async with history_lock:
                current_history_for_llm = list(conversation_history)
                conversation_history.append({"role": "user", "content": user_text})

            async for chunk in llm_service.get_response_stream(user_text, current_history_for_llm):
                if isinstance(chunk, dict) and chunk.get("type") == "usage":
                    tracker.add_llm_usage(chunk["prompt_tokens"], chunk["completion_tokens"])
                    continue
                
                if not chunk: continue
                full_ai_response += chunk
                current_sentence += chunk
                await tts_service.send_text(chunk)
                
                if re.search(r'[.?!]+(?:\s|$)', current_sentence):
                    tracker.add_tts_usage(len(current_sentence))
                    current_sentence = ""
            
            if current_sentence.strip():
                tracker.add_tts_usage(len(current_sentence))
            
            await tts_service.flush()

            async with history_lock:
                conversation_history.append({"role": "assistant", "content": full_ai_response})
                if len(conversation_history) > 20:
                     conversation_history[:] = conversation_history[-20:]
            
            logger.info(f"LLM Response Complete: {full_ai_response[:50]}...")

        except asyncio.CancelledError:
            raise
        except Exception as e:
            logger.error(f"Error in process_llm_response: {e}")
        finally:
            active_ai_task = None

    async def run_opener():
        nonlocal active_ai_task, barge_in_enabled
        try:
            opener_text = "Hi, this is Siya from HomeLead. We are seeing a massive surge in property prices in Jaipur this month, are you still looking to buy?"
            
            async with history_lock:
                conversation_history.append({"role": "assistant", "content": opener_text})
            
            logger.info(f"Sending Siya's opener: {opener_text}")
            await tts_service.send_text(opener_text)
            await tts_service.flush()
            
            await asyncio.sleep(6) 
            barge_in_enabled = True
            logger.info("Barge-in enabled after opener")
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logger.error(f"Error in run_opener: {e}")
        finally:
            active_ai_task = None

    async def on_deepgram_message(result, **kwargs):
        nonlocal active_ai_task, barge_in_enabled
        transcript = ""
        is_final = False
        
        try:
            # SDK v3 pattern
            if result.channel and result.channel.alternatives:
                transcript = result.channel.alternatives[0].transcript
                is_final = result.is_final
            
            if not transcript or not transcript.strip():
                return
            
            logger.info(f"STT ({'Final' if is_final else 'Interim'}): {transcript}")
            
            if len(transcript.strip()) > 0:
                if active_ai_task is not None and not active_ai_task.done() and barge_in_enabled:
                    await clear_audio_state()

            if is_final:
                await clear_audio_state()
                active_ai_task = asyncio.create_task(process_llm_response(transcript))

        except Exception as e:
            logger.error(f"Failed to extract transcript: {e}")

    live_transcriber = LiveTranscriber(on_deepgram_message)
    if await live_transcriber.connect():
        logger.info(f"[{conn_id}] Connected to Deepgram")
    else:
        logger.error(f"[{conn_id}] Failed to connect to Deepgram")
        await websocket.close()
        return

    try:
        while True:
            data = await websocket.receive_text()
            msg = json.loads(data)
            
            if msg['event'] == 'start':
                stream_sid = msg['start']['streamSid']
                logger.info(f"[{conn_id}] Stream started: {stream_sid}")
                active_ai_task = asyncio.create_task(run_opener())
                
            elif msg['event'] == 'media':
                payload = msg['media']['payload']
                audio_data = base64.b64decode(payload)
                tracker.add_stt_audio(len(audio_data))
                await live_transcriber.send_audio(audio_data)
                
            elif msg['event'] == 'stop':
                logger.info(f"[{conn_id}] Stream stopped")
                break
                
    except WebSocketDisconnect:
        logger.info("Twilio disconnected")
    except Exception as e:
        logger.error(f"Main Loop Error: {e}")
    finally:
        await live_transcriber.stop()
        await tts_service.close()
        if active_ai_task:
            active_ai_task.cancel()
        try:
            await websocket.close()
        except: pass

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
 