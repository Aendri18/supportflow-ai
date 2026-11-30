"""SQLite persistence for fictional support accounts and demo sessions."""

import hmac
import json
import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from . import config

# Limits and amounts are integer cents; demo credentials are intentionally public.
CUSTOMERS = {
    'CUST-001': {'pin': '1111', 'tier': 'Basic', 'contract': 'None', 'limit': 2500},
    'CUST-002': {'pin': '1234', 'tier': 'Pro', 'contract': 'None', 'limit': 10000},
    'CUST-003': {'pin': '3333', 'tier': 'Enterprise', 'contract': 'Active', 'limit': 25000},
}
DEMO_TRANSACTION = 'DUP-075'
DEMO_AMOUNT = 7500


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(config.DB, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init() -> None:
    with connection() as conn:
        conn.executescript('''
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY, state TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS refunds (
                session TEXT, customer TEXT, transaction_id TEXT,
                amount INTEGER, ref TEXT,
                PRIMARY KEY(session, customer, transaction_id)
            );
            CREATE TABLE IF NOT EXISTS tickets (
                ref TEXT PRIMARY KEY, session TEXT, reason TEXT
            );
        ''')


def load(sid: str) -> dict[str, Any]:
    with connection() as conn:
        row = conn.execute('SELECT state FROM sessions WHERE id=?', (sid,)).fetchone()
    return json.loads(row['state']) if row else {
        'customer': None, 'history': [], 'pending': None
    }


def save(sid: str, state: dict[str, Any]) -> None:
    with connection() as conn:
        conn.execute(
            'INSERT INTO sessions VALUES (?,?) '
            'ON CONFLICT(id) DO UPDATE SET state=excluded.state',
            (sid, json.dumps(state)),
        )


def verify(customer: str, pin: str) -> bool:
    record = CUSTOMERS.get(customer)
    return bool(record and hmac.compare_digest(record['pin'], pin))


def details(customer: str) -> dict[str, Any]:
    return {key: value for key, value in CUSTOMERS[customer].items() if key != 'pin'}


def refund_reference(sid: str, customer: str) -> str | None:
    with connection() as conn:
        row = conn.execute(
            'SELECT ref FROM refunds WHERE session=? AND customer=? AND transaction_id=?',
            (sid, customer, DEMO_TRANSACTION),
        ).fetchone()
    return row['ref'] if row else None


def refund_eligible(customer: str, amount: int) -> bool:
    account = details(customer)
    return (
        amount == DEMO_AMOUNT
        and amount <= account['limit']
        and account['contract'] != 'Active'
    )


def refund(sid: str, customer: str, amount: int, confirmed: bool) -> dict[str, Any]:
    # The unique constraint, not the UI, is the final idempotency boundary.
    if not confirmed or not refund_eligible(customer, amount):
        return {'ok': False, 'reason': 'Refund not authorized by the account and duplicate invoice policy.'}
    with connection() as conn:
        ref = 'REF-' + uuid.uuid4().hex[:8].upper()
        cursor = conn.execute(
            'INSERT OR IGNORE INTO refunds VALUES (?,?,?,?,?)',
            (sid, customer, DEMO_TRANSACTION, amount, ref),
        )
        if cursor.rowcount == 0:
            row = conn.execute(
                'SELECT ref FROM refunds WHERE session=? AND customer=? AND transaction_id=?',
                (sid, customer, DEMO_TRANSACTION),
            ).fetchone()
            return {'ok': True, 'duplicate': True, 'ref': row['ref']}
    return {'ok': True, 'duplicate': False, 'ref': ref}


def ticket(sid: str, reason: str) -> str:
    ref = 'ESC-' + uuid.uuid4().hex[:8].upper()
    with connection() as conn:
        conn.execute('INSERT INTO tickets VALUES (?,?,?)', (ref, sid, reason[:500]))
    return ref
