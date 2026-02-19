import os
import json
import logging
from typing import Any, Dict, Deque, List
from collections import defaultdict, deque
from datetime import datetime, timezone
import uvicorn
import socketio
from fastapi import FastAPI, HTTPException, status
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from dotenv import load_dotenv
from openai import OpenAI, OpenAIError
from configs.config import load_config
from configs.logging_config import setup_logging
from src.session import Session
from src.telemetry import Telemetry
from src.server import RpcServer
from tools import ALL_TOOLS
from utils.ref_mapping import async_replace_ids_with_names
from utils.lite_llm import light_llm
from utils.app_utils import call_tool

load_dotenv()
logger = logging.getLogger("mcp.host")
logger.setLevel(logging.DEBUG)

fastapi_app = FastAPI()
sio = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins=["https://homelead.in", "http://localhost:3000"],
)
app = socketio.ASGIApp(sio, fastapi_app)

HISTORY_STORE: Dict[str, Deque[Dict[str, str]]] = defaultdict(lambda: deque(maxlen=3))  # Reduced from 6 to 3
list_collections_cache: Dict[str, Any] = {}
baked_functions: List[Dict[str, Any]] = []  # Pre-baked functions with enums

class ChatRequest(BaseModel):
    company_id: str
    query: str

class ChatResponse(BaseModel):
    reply: str

def count_tokens(text: str) -> int:
    """Simple token counting approximation (1 token ≈ 4 characters)"""
    return len(text) // 4

def count_message_tokens(messages: List[Dict[str, Any]]) -> int:
    """Count tokens in a list of messages"""
    total = 0
    for msg in messages:
        if isinstance(msg.get('content'), str):
            total += count_tokens(msg['content'])
        if msg.get('function_call'):
            if msg['function_call'].get('name'):
                total += count_tokens(msg['function_call']['name'])
            if msg['function_call'].get('arguments'):
                total += count_tokens(msg['function_call']['arguments'])
    return total

def count_functions_tokens(functions: List[Dict[str, Any]]) -> int:
    """Count tokens in function definitions"""
    return count_tokens(json.dumps(functions))

def get_relevant_functions(query: str) -> List[Dict[str, Any]]:
    """Dynamically filter functions based on query intent"""
    query_lower = query.lower()
    relevant_funcs = []
    
    # Always include these core functions
    core_funcs = ["count", "find"]
    
    # Add specific functions based on query
    if "schema" in query_lower or "structure" in query_lower:
        core_funcs.append("collection_schema")
    if "search" in query_lower or "fuzzy" in query_lower:
        core_funcs.append("search")
    if "aggregate" in query_lower or "group" in query_lower or "sum" in query_lower:
        core_funcs.append("aggregate")
    
    # Filter baked functions to only include relevant ones
    for func in baked_functions:
        if func["name"] in core_funcs:
            relevant_funcs.append(func)
    
    return relevant_funcs

def _ct(name: str, args: Dict[str, Any], company_id: str):
    return call_tool(name, args, company_id, session, rpc_server)

fastapi_app.mount("/static", StaticFiles(directory="frontend"), name="static")

@fastapi_app.get("/")
async def index():
    return FileResponse("frontend/index.html")

@fastapi_app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    try:
        # Count tokens for user query
        user_query_tokens = count_tokens(req.query)
        print(f"🔍 USER QUERY TOKENS: {user_query_tokens}")
        
        route = await light_llm(req.query)
        
        # Count tokens for lite LLM response
        lite_llm_tokens = count_tokens(route)
        print(f"🧠 LITE LLM TOKENS: {lite_llm_tokens}")
        
        if route == '{"route":"data"}':
            return await _run_chat(req)
        return ChatResponse(reply=route)

    except HTTPException:
        raise
    except Exception:
        logger.exception("Unexpected error in /chat")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error, please try again later"
        )

async def _run_chat(req: ChatRequest) -> ChatResponse:
    logger.info("Chat start ← %s: %s", req.company_id, req.query)
    history = list(HISTORY_STORE[req.company_id])
    
    # Initialize token counters
    total_tokens = 0
    user_query_tokens = count_tokens(req.query)
    total_tokens += user_query_tokens
    print(f"📝 RUN CHAT - USER QUERY TOKENS: {user_query_tokens}")

    # Get relevant functions for this query (token optimization)
    relevant_functions = get_relevant_functions(req.query)
    functions_tokens = count_functions_tokens(relevant_functions)
    print(f"🛠️  OPTIMIZED FUNCTIONS TOKENS: {functions_tokens}")
    total_tokens += functions_tokens

    def _openai_chat(msgs: List[Dict[str, Any]], funcs: List[Dict[str, Any]]):
        nonlocal total_tokens
        try:
            # Count input tokens
            input_tokens = count_message_tokens(msgs)
            print(f"📨 OPENAI INPUT TOKENS: {input_tokens}")
            
            response = fastapi_app.state.openai_client.chat.completions.create(
                model         = fastapi_app.state.openai_model,
                messages      = msgs,
                functions     = funcs,
                function_call = "auto",
                timeout       = fastapi_app.state.openai_timeout,
                max_tokens    = 300,  # Cap output tokens
            )
            
            # Count output tokens
            output_tokens = 0
            msg = response.choices[0].message
            if msg.content:
                output_tokens += count_tokens(msg.content)
            if msg.function_call:
                output_tokens += count_tokens(msg.function_call.name or "")
                output_tokens += count_tokens(msg.function_call.arguments or "")
            
            print(f"📤 OPENAI OUTPUT TOKENS: {output_tokens}")
            total_tokens += input_tokens + output_tokens
            
            return response
        except OpenAIError as e:
            logger.error("OpenAIError: %s", e)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="LLM unavailable, please retry"
            )
        except Exception:
            logger.exception("Unexpected error calling OpenAI")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Error processing LLM request"
            )

    # Minimal system prompt (under 100 tokens)
    today = datetime.now(timezone.utc).date().isoformat()
    system_msg = {
        "role": "system",
        "content": (
            "You are Homelead AI – a helpful, friendly assistant for real estate questions.\n\n"
            "**Tools Available:**\n"
            "• `list_collections()`\n"
            "• `collection_schema(collection, maxValues?)`\n"
            "• `count(collection, filter)`\n"
            "• `find(collection, filter, limit?)`\n"
            "• `aggregate(collection, pipeline)`\n"
            "• `search(term, fuzzy_threshold?)`\n\n"
            "**Guidelines:**\n"
            "1. For sales query, use the property-booking collection.\n"
            "2. After selecting the tool, use the schema to generate good filters to get accurate response.\n"
        )
    }
    
    # Build minimal message history
    messages = [
        system_msg,
        *history[-2:],  # Only last 2 turns
        {"role": "user", "content": req.query}
    ]

    # 1) Call the model once to pick & run the function
    full_resp = _openai_chat(messages, relevant_functions)
    rsp = full_resp.choices[0].message

    # 2) If it’s a function call, execute it and append the result
    if rsp.function_call:
        name = rsp.function_call.name
        args = json.loads(rsp.function_call.arguments or "{}")

        out, empty = _ct(name, args, req.company_id)
        try:
            out = await async_replace_ids_with_names(out)
        except Exception:
            logger.warning("Name replacement failed for tool output", exc_info=True)

        tool_tokens = count_tokens(json.dumps(out))
        print(f"🔧 TOOL '{name}' RESULT TOKENS: {tool_tokens}")
        total_tokens += tool_tokens

        messages.append({"role": "function", "name": name, "content": json.dumps(out)})
        raw = json.dumps(out)
    else:
        # Model returned text directly
        raw = rsp.content or ""

    # 3) Decide if we need a summary or can use raw
    raw_tokens = count_tokens(raw)
    print(f"📄 RAW RESPONSE TOKENS: {raw_tokens}")
    if raw_tokens <= 50:
        summary = raw
        print("📝 USING RAW RESPONSE (ALREADY CONCISE)")
    else:
        # Do a single summary call without functions
        summary_input = f"Q: {req.query}\nData: {raw}"
        sin_tok = count_tokens(summary_input)
        print(f"📋 SUMMARY INPUT TOKENS: {sin_tok}")
        total_tokens += sin_tok

        sum_resp = fastapi_app.state.openai_client.chat.completions.create(
            model       = fastapi_app.state.openai_model,
            messages    = [
                {"role": "system", "content": "Write a clear 2–3 line answer."},
                {"role": "user",   "content": summary_input},
            ],
            max_tokens  = 150,
            temperature = 0.0,
            timeout     = fastapi_app.state.openai_timeout,
        )
        summary = sum_resp.choices[0].message.content.strip()
        sum_tok = count_tokens(summary)
        print(f"📝 FINAL SUMMARY TOKENS: {sum_tok}")
        total_tokens += sum_tok

    # Persist history
    HISTORY_STORE[req.company_id].append({"role": "user", "content": req.query})
    HISTORY_STORE[req.company_id].append({"role": "assistant", "content": summary})
    
    # Print total token count
    print(f"💰 TOTAL TOKENS FOR THIS QUERY: {total_tokens}")
    print("=" * 50)
    
    return ChatResponse(reply=summary)

@sio.event
async def connect(sid, environ):
    logger.info("Socket.IO connect: %s", sid)

@sio.event
async def disconnect(sid):
    logger.info("Socket.IO disconnect: %s", sid)

@sio.on("user_query")
async def on_user_query(sid, data):
    try:
        req = ChatRequest(**data)
        res = await _run_chat(req)
        await sio.emit("assistant_reply", {"reply": res.reply}, room=sid)

    except HTTPException as he:
        logger.info("User-visible error (%s): %s", he.status_code, he.detail)
        await sio.emit("assistant_error", {"error": he.detail}, room=sid)

    except Exception:
        logger.exception("Unexpected error in socket handler")
        await sio.emit("assistant_error", {"error": "Internal server error"}, room=sid)

@fastapi_app.on_event("startup")
def on_startup():
    global config, session, telemetry, rpc_server, list_collections_cache, baked_functions

    config = load_config()
    session = Session(config); session.connect()
    telemetry = Telemetry(config)
    rpc_server = RpcServer(session, config, telemetry)
    setup_logging(rpc_server, config.log_path, config.log_level)

    for T in ALL_TOOLS:
        rpc_server.register_tool(T)
    for cap in ("logging", "streaming", "interrupt"):
        rpc_server.capability(cap)
    rpc_server.resource("config://config", lambda: config.__dict__)
    telemetry.record("server_start", 0, True)

    key = os.getenv("OPENAI_API_KEY") or config.openai_api_key
    if not key:
        raise RuntimeError("OPENAI_API_KEY is required")
    fastapi_app.state.openai_client = OpenAI(api_key=key)
    fastapi_app.state.openai_model = config.model_name or "gpt-4o-mini"
    fastapi_app.state.openai_timeout = getattr(config, "openai_timeout", 30)

    # Get collections cache
    list_collections_cache, _ = _ct(
        "list_collections", {}, config.company_id or "000000000000000000000000"
    )
    
    # Pre-bake functions with enums (optimization)
    baked_functions = [t.openai_schema() for t in rpc_server.tools.values()]
    colls = list_collections_cache["result"]
    for fn in baked_functions:
        if fn["name"] in {"collection_schema", "count", "aggregate", "find"}:
            fn["parameters"]["properties"]["collection"]["enum"] = colls
    
    logger.info("Host ready – model=%s, collections=%d", fastapi_app.state.openai_model, len(colls))

@fastapi_app.on_event("shutdown")
def on_shutdown():
    telemetry.record("server_stop", 0, True)
    telemetry.shutdown()
    rpc_server.close()

if __name__ == "__main__":
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=int(os.getenv("PORT", 8000)),
        log_level="info",
        reload=False
    )
