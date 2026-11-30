"""HTTP/SSE and WebSocket transport for the support agent."""

import asyncio
import hmac
import json
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from weakref import WeakValueDictionary

import httpx
from fastapi import FastAPI, HTTPException, Request, WebSocket
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agent, config, database as db
from .provider import headers
from .voice import bridge


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init()
    yield


app = FastAPI(title='SupportFlow AI', lifespan=lifespan)
RATE_WINDOW_SECONDS = 60
REQUESTS_PER_WINDOW = 30
MAX_VOICE_CONNECTIONS_PER_IP = 2
limits: dict[str, deque[float]] = defaultdict(deque)
locks: WeakValueDictionary = WeakValueDictionary()
voice_connections: dict[str, int] = defaultdict(int)


def authorized(code: str) -> bool:
    return not config.ACCESS or hmac.compare_digest(
        (code or '').encode(), config.ACCESS.encode()
    )


def rate_allowed(key: str) -> bool:
    now = time.monotonic()
    # Remove idle buckets as traffic arrives to avoid retaining old IP addresses.
    for old_key, timestamps in list(limits.items()):
        if not timestamps or now - timestamps[-1] >= RATE_WINDOW_SECONDS:
            del limits[old_key]
    queue = limits[key]
    while queue and now - queue[0] >= RATE_WINDOW_SECONDS:
        queue.popleft()
    if len(queue) >= REQUESTS_PER_WINDOW:
        return False
    queue.append(now)
    return True


def check(request: Request) -> None:
    key = request.client.host if request.client else 'unknown'
    if not rate_allowed(key):
        raise HTTPException(429, 'Demo rate limit: retry in a minute', headers={'Retry-After': '60'})
    if not authorized(request.headers.get('x-demo-code', '')):
        raise HTTPException(401, 'Invalid demo access code')


class Chat(BaseModel):
    session_id: str = Field(pattern=r'^[a-fA-F0-9-]{36}$')
    message: str = Field(min_length=1, max_length=1500)
    simulate: bool = False


class Speech(BaseModel):
    text: str = Field(min_length=1, max_length=2500)


@app.get('/api/health')
def health():
    return {
        'status': 'healthy',
        'mode': 'live' if config.LIVE else 'offline',
        'access_required': bool(config.ACCESS),
        'provider': config.PROVIDER if config.LIVE else 'offline',
        'voice_available': config.LIVE,
    }


@app.post('/api/chat')
async def chat(body: Chat, request: Request):
    check(request)
    lock = locks.setdefault(body.session_id, asyncio.Lock())

    async def stream():
        # Serialize turns for the same session, including voice-originated turns.
        async with lock:
            async for event in agent.run(body.session_id, body.message, body.simulate):
                if await request.is_disconnected():
                    break
                yield 'data: ' + json.dumps(event) + '\n\n'

    return StreamingResponse(
        stream(), media_type='text/event-stream',
        headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'},
    )


@app.websocket('/api/voice')
async def voice(ws: WebSocket):
    key = ws.client.host if ws.client else 'unknown'
    if not rate_allowed(key) or voice_connections.get(key, 0) >= MAX_VOICE_CONNECTIONS_PER_IP:
        await ws.close(code=1013)
        return
    # Access cookie is issued over HTTP; credentials never appear in browser URLs.
    if not authorized(ws.cookies.get('supportflow_access', '')):
        await ws.close(code=1008)
        return
    voice_connections[key] += 1
    try:
        await bridge(ws)
    finally:
        voice_connections[key] -= 1
        if voice_connections[key] == 0:
            del voice_connections[key]


@app.post('/api/access')
async def access(request: Request):
    check(request)
    response = JSONResponse({'ok': True})
    response.set_cookie(
        'supportflow_access', request.headers.get('x-demo-code', ''),
        httponly=True, samesite='strict', secure=request.url.scheme == 'https',
        max_age=3600,
    )
    return response


@app.post('/api/speech')
async def speech(body: Speech, request: Request):
    check(request)
    if not config.LIVE:
        raise HTTPException(503, 'Voice provider not configured')
    if config.PROVIDER == 'gemini':
        from .gemini_voice import speech_stream

        stream = speech_stream(body.text)
        try:
            first = await anext(stream)
        except Exception:
            await stream.aclose()
            raise HTTPException(502, 'Gemini speech unavailable; use text or browser speech fallback')

        async def gemini_audio():
            try:
                yield first
                async for data in stream:
                    yield data
            finally:
                await stream.aclose()

        return StreamingResponse(gemini_audio(), media_type='application/octet-stream')

    client = httpx.AsyncClient(timeout=30)
    try:
        response = await client.send(
            client.build_request(
                'POST', 'https://api.openai.com/v1/audio/speech', headers=headers(),
                json={'model': config.TTS, 'voice': 'alloy', 'input': body.text, 'response_format': 'pcm'},
            ), stream=True,
        )
        response.raise_for_status()
    except Exception:
        await client.aclose()
        raise HTTPException(502, 'Speech unavailable; use chat')

    async def audio():
        try:
            async for data in response.aiter_bytes():
                yield data
        finally:
            await response.aclose()
            await client.aclose()

    return StreamingResponse(audio(), media_type='application/octet-stream')


dist = config.ROOT / 'frontend/dist'
if (dist / 'assets').is_dir():
    app.mount('/assets', StaticFiles(directory=dist / 'assets'), name='assets')


@app.get('/')
def home():
    if (dist / 'index.html').exists():
        return FileResponse(dist / 'index.html')
    return {'message': 'Backend running. Start frontend using npm run dev or build it first.'}
