import json, re, math, hashlib, asyncio
from . import config
from .provider import request
DOCS=json.loads((config.ROOT/'data/policies.json').read_text())
def chunk_documents(docs, size=80, overlap=12):
    chunks=[]
    for doc in docs:
        words=doc['text'].split(); start=0
        while start<len(words):
            end=min(start+size,len(words)); chunks.append({**doc,'chunk_id':f"{doc['id']}-{start}",'text':' '.join(words[start:end])})
            if end==len(words): break
            start=end-overlap
    return chunks
CHUNKS=chunk_documents(DOCS)
def lexical(text):
    vec=[0.0]*256
    for word in re.findall(r'[a-z0-9]+',text.lower()):
        if word in {'a','the','to','and','i','my','can','of','is','for','me','you','please','in','are','do','how'}: continue
        idx=int.from_bytes(hashlib.sha256(word.encode()).digest()[:4],'big')%256; vec[idx]+=1
    norm=math.sqrt(sum(x*x for x in vec)) or 1
    return [x/norm for x in vec]
_store=None
_lock=asyncio.Lock()
async def retrieve(query,tier=None):
    global _store
    if not config.LIVE:
        v=lexical(query); matches=[]
        for d in CHUNKS:
            if tier and tier not in d['tiers']: continue
            if not tier and len(d['tiers'])!=3: continue
            score=sum(a*b for a,b in zip(v,lexical(d['title']+' '+d['text'])))
            matches.append({**d,'score':round(score,4)})
        return sorted(matches,key=lambda x:x['score'],reverse=True)[:3],0
    from qdrant_client import QdrantClient, models
    tokens=0
    async with _lock:
        if _store is None:
            result=await request('/embeddings',{'model':config.EMBED,'input':[d['title']+' '+d['text'] for d in CHUNKS]})
            n=result.get('usage',{}).get('total_tokens'); tokens=tokens+n if tokens is not None and n is not None else None
            vectors=[x['embedding'] for x in sorted(result['data'],key=lambda x:x['index'])]
            store=QdrantClient(':memory:')
            store.create_collection('policies',vectors_config=models.VectorParams(size=len(vectors[0]),distance=models.Distance.COSINE))
            store.upsert('policies',points=[models.PointStruct(id=i,vector=v,payload=d) for i,(v,d) in enumerate(zip(vectors,CHUNKS))]); _store=store
    result=await request('/embeddings',{'model':config.EMBED,'input':query}); n=result.get('usage',{}).get('total_tokens'); tokens=tokens+n if tokens is not None and n is not None else None
    hits=_store.query_points('policies',query=result['data'][0]['embedding'],limit=len(CHUNKS)).points
    return [{**h.payload,'score':round(h.score,4)} for h in hits if (tier in h.payload['tiers'] if tier else len(h.payload['tiers'])==3)][:3],tokens
