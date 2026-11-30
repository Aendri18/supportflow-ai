import asyncio,json
from fastapi import WebSocket
from websockets.asyncio.client import connect
from . import config
async def bridge(ws:WebSocket):
    await ws.accept()
    if not config.LIVE:
        await ws.send_json({'type':'error','message':'Add API credentials to enable live transcription.'}); await ws.close(); return
    try:
        if config.PROVIDER=='gemini':
            from .gemini_voice import transcription
            await transcription(ws)
            return
        async with connect('wss://api.openai.com/v1/realtime?intent=transcription',additional_headers={'Authorization':f'Bearer {config.KEY}'},open_timeout=10,max_size=2**20) as upstream:
            await upstream.send(json.dumps({'type':'session.update','session':{'type':'transcription','audio':{'input':{'format':{'type':'audio/pcm','rate':24000},'transcription':{'model':config.STT},'turn_detection':None}}}}))
            async def incoming():
                while True:
                    data=await ws.receive_json()
                    if data.get('type')=='input_audio_buffer.append' and isinstance(data.get('audio'),str) and len(data['audio'])<50000: await upstream.send(json.dumps({'type':data['type'],'audio':data['audio']}))
                    elif data.get('type')=='input_audio_buffer.commit': await upstream.send(json.dumps({'type':data['type']}))
            async def outgoing():
                async for msg in upstream:
                    data=json.loads(msg); typ=data.get('type','')
                    if typ in ('session.updated','error','conversation.item.input_audio_transcription.delta','conversation.item.input_audio_transcription.completed','conversation.item.input_audio_transcription.failed'): await ws.send_json(data if typ!='error' else {'type':'error','message':'Transcription provider error. Check credentials/model.'})
            tasks=[asyncio.create_task(incoming()),asyncio.create_task(outgoing())]
            try:
                async with asyncio.timeout(180): await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
            finally:
                for task in tasks: task.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
    except Exception:
        try: await ws.send_json({'type':'error','message':'Voice disconnected. Reconnect or use chat.'})
        except Exception: pass
    finally:
        try: await ws.close()
        except Exception: pass
