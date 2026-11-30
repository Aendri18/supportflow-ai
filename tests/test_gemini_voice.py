import asyncio, base64, json
import httpx
from backend import gemini_voice as gv


def test_transcription_events():
    e=list(gv.transcript_events({'serverContent':{'interimInputTranscription':{'text':'reset my'},'inputTranscription':{'text':'reset my password'}}}))
    assert e==[{'type':'transcript.partial','text':'reset my'},{'type':'transcript.final','transcript':'reset my password'}]
    assert not list(gv.transcript_events({'setupComplete':{}}))


def test_stream_pcm(monkeypatch):
    raw=b'\x00\x01\xff\xff'
    event={'event_type':'step.delta','delta':{'type':'audio','data':base64.b64encode(raw).decode()}}
    def handler(req):
        assert req.url.path=='/v1beta/interactions'
        body=json.loads(req.content)
        assert body['stream'] and body['response_format']['sample_rate']==24000
        return httpx.Response(200,text='data: '+json.dumps(event)+'\n\ndata: [DONE]\n\n')
    real=httpx.AsyncClient
    monkeypatch.setattr(gv.httpx,'AsyncClient',lambda **kw:real(transport=httpx.MockTransport(handler),**kw))
    monkeypatch.setattr(gv.config,'KEY','mock-test-key')
    async def run():
        assert b''.join([c async for c in gv.speech_stream('Hello')])==raw
    asyncio.run(run())
