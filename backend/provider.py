import httpx
from . import config

def headers():
    return {'Authorization':f'Bearer {config.KEY}'}

async def google(path, payload):
    async with httpx.AsyncClient(timeout=45) as client:
        r=await client.post('https://generativelanguage.googleapis.com/v1beta/'+path,json=payload,headers={'x-goog-api-key':config.KEY})
        r.raise_for_status()
        return r.json()

async def request(path, payload):
    if config.PROVIDER == 'gemini':
        if path == '/chat/completions':
            system='\n'.join(m['content'] for m in payload['messages'] if m['role']=='system')
            contents=[{'role':'model' if m['role']=='assistant' else 'user','parts':[{'text':m['content']}]} for m in payload['messages'] if m['role']!='system']
            data=await google(f'models/{config.CHAT}:generateContent',{'systemInstruction':{'parts':[{'text':system}]},'contents':contents,'generationConfig':{'responseMimeType':'application/json','maxOutputTokens':256,'temperature':0}})
            text=''.join(p.get('text','') for p in data['candidates'][0]['content']['parts'] if not p.get('thought'))
            u=data.get('usageMetadata',{})
            return {'choices':[{'message':{'content':text}}],'usage':{'prompt_tokens':u.get('promptTokenCount',0),'completion_tokens':u.get('candidatesTokenCount',0)+u.get('thoughtsTokenCount',0)}}
        if path == '/embeddings':
            model='models/'+config.EMBED
            inp=payload['input']; batch=isinstance(inp,list)
            texts=inp if batch else [inp]
            items=[{'model':model,'content':{'parts':[{'text':t}]},'taskType':'RETRIEVAL_DOCUMENT' if batch else 'RETRIEVAL_QUERY'} for t in texts]
            if batch:
                data=await google(model+':batchEmbedContents',{'requests':items})
                vectors=data['embeddings']
            else:
                data=await google(model+':embedContent',items[0]); vectors=[data['embedding']]
            if len(vectors)!=len(texts): raise ValueError('Unexpected embedding count')
            usage=data.get('usageMetadata',{}).get('promptTokenCount')
            # Older embedding models may not report token usage. Keep it unknown, not zero.
            return {'data':[{'index':i,'embedding':v['values']} for i,v in enumerate(vectors)],'usage':{'total_tokens':usage}}
        raise ValueError('Unsupported Gemini operation')
    async with httpx.AsyncClient(timeout=20) as client:
        r=await client.post('https://api.openai.com/v1'+path,json=payload,headers=headers()); r.raise_for_status(); return r.json()
