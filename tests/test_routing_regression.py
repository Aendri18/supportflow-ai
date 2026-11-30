import asyncio, uuid
from backend import agent, config, database as db

def test_live_classifier_false_negative(monkeypatch,tmp_path):
    monkeypatch.setattr(config,'DB',str(tmp_path/'routing.sqlite3'))
    monkeypatch.setattr(config,'LIVE',True)
    monkeypatch.setattr(config,'THRESHOLD',.60)
    db.init()
    calls=[]
    async def classifier(*args,**kwargs):
        return {'choices':[{'message':{'content':'{"intent":"unknown"}'}}], 'usage':{'prompt_tokens':20,'completion_tokens':5}}
    async def retrieval(query,tier=None):
        calls.append(query)
        return [{'id':'TECH-1','text':'Use the password reset link on the login screen.','score':.85}], 4
    monkeypatch.setattr(agent,'request',classifier)
    monkeypatch.setattr(agent.rag,'retrieve',retrieval)
    async def scenario():
        sid=str(uuid.uuid4())
        events=[e async for e in agent.run(sid,'How do I reset my password?')]
        assert any(e.get('intent')=='policy' for e in events)
        assert 'TECH-1' in ''.join(e['text'] for e in events if e['type']=='delta')
        assert len(calls)==1
        events=[e async for e in agent.run(sid,'What is the capital of Mars?')]
        assert 'Escalation ticket' in ''.join(e['text'] for e in events if e['type']=='delta')
        assert len(calls)==1
    asyncio.run(scenario())
