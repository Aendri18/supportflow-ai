import asyncio
import uuid

import pytest

from backend import agent, config, database as db


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(config, 'DB', str(tmp_path / 'demo.sqlite3'))
    monkeypatch.setattr(config, 'LIVE', False)
    db.init()


async def ask(sid, message):
    events = [event async for event in agent.run(sid, message)]
    return ''.join(event['text'] for event in events if event['type'] == 'delta')


def test_greeting_does_not_open_ticket():
    sid = str(uuid.uuid4())
    assert 'Hello!' in asyncio.run(ask(sid, 'Hello.'))
    with db.connection() as conn:
        assert conn.execute('SELECT COUNT(*) FROM tickets').fetchone()[0] == 0


def test_refund_retry_returns_existing_reference():
    async def scenario():
        sid = str(uuid.uuid4())
        await ask(sid, 'CUST-002 PIN 1234')
        assert 'confirm' in await ask(sid, 'Refund $75')
        assert 'processed' in await ask(sid, 'confirm')
        ref = db.refund_reference(sid, 'CUST-002')
        answer = await ask(sid, 'Refund $75')
        assert ref in answer and 'no duplicate' in answer
        assert db.load(sid)['pending'] is None
        # Direct retries at the persistence layer must also be idempotent.
        assert db.refund(sid, 'CUST-002', 7500, True)['ref'] == ref
        with db.connection() as conn:
            assert conn.execute('SELECT COUNT(*) FROM refunds').fetchone()[0] == 1
    asyncio.run(scenario())


def test_negative_amount_not_authorized():
    async def scenario():
        sid = str(uuid.uuid4())
        await ask(sid, 'CUST-002 PIN 1234')
        assert 'cannot be automatically authorized' in await ask(sid, 'Refund -$75')
        assert db.load(sid)['pending'] is None
    asyncio.run(scenario())
