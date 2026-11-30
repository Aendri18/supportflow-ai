import asyncio
from backend import config, provider

def test_gemini_adapter(monkeypatch):
    monkeypatch.setattr(config,'PROVIDER','gemini')
    monkeypatch.setattr(config,'CHAT','gemini-3.5-flash-lite')
    monkeypatch.setattr(config,'EMBED','gemini-embedding-001')
    async def fake(path,payload):
        if path.endswith(':generateContent'):
            assert payload['generationConfig']['responseMimeType']=='application/json'
            return {'candidates':[{'content':{'parts':[{'text':'{"intent":"policy"}'}]}}], 'usageMetadata':{'promptTokenCount':10,'candidatesTokenCount':3}}
        if path.endswith(':batchEmbedContents'):
            assert payload['requests'][0]['taskType']=='RETRIEVAL_DOCUMENT'
            return {'embeddings':[{'values':[1.,0.]},{'values':[0.,1.]}]}
        assert payload['taskType']=='RETRIEVAL_QUERY'
        return {'embedding':{'values':[1.,0.]},'usageMetadata':{'promptTokenCount':5}}
    monkeypatch.setattr(provider,'google',fake)
    async def check():
        r=await provider.request('/chat/completions',{'messages':[{'role':'system','content':'Classify'},{'role':'user','content':'Password reset'}]})
        assert r['choices'][0]['message']['content']=='{"intent":"policy"}'
        assert r['usage']['prompt_tokens']==10
        r=await provider.request('/embeddings',{'input':['a','b']}); assert len(r['data'])==2 and r['usage']['total_tokens'] is None
        r=await provider.request('/embeddings',{'input':'a'}); assert r['data'][0]['embedding']==[1.,0.] and r['usage']['total_tokens']==5
    asyncio.run(check())
