import asyncio, uuid
import pytest
from backend import config, database as db, agent
@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(config,'DB',str(tmp_path/'test.sqlite3'));monkeypatch.setattr(config,'LIVE',False); db.init()
async def run(sid,text,simulate=False):
    return [e async for e in agent.run(sid,text,simulate)]
def output(events): return ''.join(e['text'] for e in events if e['type']=='delta')
def test_refund_and_idempotency():
    async def scenario():
        sid=str(uuid.uuid4()); assert 'Identity verified' in output(await run(sid,'CUST-002 PIN 1234'))
        assert 'confirm' in output(await run(sid,'Refund my duplicate $75 payment'))
        events=await run(sid,'confirm'); assert 'Mock refund of $75 processed' in output(events)
        assert len([e for e in events if e.get('status')=='completed'])>=3
        assert 'Already processed' in output(await run(sid,'Refund $75'))
        assert 'no pending refund' in output(await run(sid,'confirm'))
    asyncio.run(scenario())
def test_denied_and_scope():
    async def scenario():
        sid=str(uuid.uuid4()); assert 'verify identity' in output(await run(sid,'refund $75')).lower()
        await run(sid,'CUST-002 PIN 1234'); assert 'cannot be automatically authorized' in output(await run(sid,'refund $500'))
        assert 'Escalation ticket' in output(await run(sid,'What is the capital of Mars?'))
        assert any(e['type']=='error' for e in await run(sid,'refund',True))
    asyncio.run(scenario())
def test_active_contract():
    async def scenario():
        sid=str(uuid.uuid4()); await run(sid,'CUST-003 PIN 3333'); assert 'ticket' in output(await run(sid,'refund $75')).lower()
    asyncio.run(scenario())
