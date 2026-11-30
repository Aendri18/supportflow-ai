"""Gemini audio adapter. Transcripts enter the shared agent, never bypass it."""
import asyncio
import base64
import json
import os
from urllib.parse import quote
import httpx
from websockets.asyncio.client import connect
from . import config

STT = os.getenv('GEMINI_STT_MODEL', 'gemini-3.5-transcribe-live')
TTS = os.getenv('GEMINI_TTS_MODEL', 'gemini-3.8-flash-lite-tts')


def transcript_events(message):
    content = message.get('serverContent', {})
    interim = content.get('interimInputTranscription') or {}
    final = content.get('inputTranscription') or {}
    if interim.get('text'):
        yield {'type':'transcript.partial','text':interim['text']}
    if final.get('text'):
        yield {'type':'transcript.final','transcript':final['text']}


async def transcription(ws):
    # Key stays on the server. Never log the upstream connection URL.
    url = ('wss://generativelanguage.googleapis.com/ws/'
           'google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent?key='
           + quote(config.KEY, safe=''))
    async with connect(url, open_timeout=10, max_size=2**20) as upstream:
        setup = {'setup': {'model':'models/'+STT,
                          'generationConfig':{'responseModalities':['TEXT'],'speechConfig':{'voiceConfig':{}}},
                          'inputAudioTranscription':{}}}
        await upstream.send(json.dumps(setup))
        ready=json.loads(await asyncio.wait_for(upstream.recv(), timeout=12))
        if 'setupComplete' not in ready:
            raise RuntimeError('Transcription setup unsuccessful')
        await ws.send_json({'type':'session.updated','input_rate':16000})
        async def incoming():
            while True:
                data=await ws.receive_json()
                if data.get('type')=='input_audio_buffer.append':
                    audio=data.get('audio')
                    if isinstance(audio,str) and 0<len(audio)<50000:
                        # Verify valid, bounded PCM data before forwarding.
                        raw=base64.b64decode(audio,validate=True)
                        if len(raw)%2==0:
                            await upstream.send(json.dumps({'realtimeInput':{'audio':{'data':audio,'mimeType':'audio/pcm;rate=16000'}}}))
                elif data.get('type')=='input_audio_buffer.commit':
                    await upstream.send(json.dumps({'realtimeInput':{'audioStreamEnd':True}}))
        async def outgoing():
            async for msg in upstream:
                data=json.loads(msg)
                if data.get('error') or 'goAway' in data:
                    raise RuntimeError('Transcription provider unavailable')
                for event in transcript_events(data):
                    await ws.send_json(event)
        tasks=[asyncio.create_task(incoming()),asyncio.create_task(outgoing())]
        try:
            done,_=await asyncio.wait(tasks,timeout=180,return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        finally:
            for task in tasks: task.cancel()
            await asyncio.gather(*tasks,return_exceptions=True)


def audio_delta(event):
    if event.get('event_type') in ('error','interaction.failed'):
        raise RuntimeError('Speech generation failed')
    delta=event.get('delta') or {}
    if event.get('event_type')=='step.delta' and delta.get('type')=='audio' and delta.get('data'):
        raw=base64.b64decode(delta['data'],validate=True)
        if raw.startswith(b'RIFF'):
            raise ValueError('Expected headerless PCM')
        return raw
    return b''


async def speech_stream(text):
    payload={'model':TTS,'input':[{'type':'user_input','content':[{'type':'text','text':text}]}],
             'response_format':{'type':'audio','mime_type':'audio/l16','sample_rate':24000},
             'generation_config':{'speech_config':[{'voice':'Kore'}]},'stream':True}
    async with httpx.AsyncClient(timeout=httpx.Timeout(45,connect=10)) as client:
        async with client.stream('POST','https://generativelanguage.googleapis.com/v1beta/interactions',
                                 headers={'x-goog-api-key':config.KEY},json=payload) as response:
            response.raise_for_status()
            lines=[]
            async for line in response.aiter_lines():
                if line.startswith('data:'):
                    lines.append(line[5:].lstrip())
                elif not line and lines:
                    value='\n'.join(lines); lines=[]
                    if value=='[DONE]': break
                    raw=audio_delta(json.loads(value))
                    if raw: yield raw
            if lines:
                value='\n'.join(lines)
                if value!='[DONE]':
                    raw=audio_delta(json.loads(value))
                    if raw: yield raw
