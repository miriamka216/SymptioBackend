"""PostgreSQL primitives. Call inside a service-owned transaction.

Domain mutation, idempotency record and outbox insert must commit together.
Never perform a long external side effect in the idempotent callback.
"""
import hashlib
import json
from collections.abc import Callable

from shared.api import ApiError


def canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def fingerprint(value):
    return hashlib.sha256(canonical_json(value).encode()).hexdigest()


def validate_key(key):
    if not key or len(key) > 200 or any(ord(c) < 33 or ord(c) > 126 for c in key):
        raise ApiError(422, 'VALIDATION_ERROR', 'Platný Idempotency-Key je povinný.')
    return key


def ensure_tables(conn):
    """Explicit bootstrap for each service DB; not a migration runner."""
    conn.execute('''CREATE TABLE IF NOT EXISTS evalvo_idempotency (
        actor_id text NOT NULL, operation text NOT NULL, idem_key text NOT NULL,
        fingerprint text NOT NULL, response jsonb NOT NULL,
        expires_at timestamptz NOT NULL,
        PRIMARY KEY (actor_id, operation, idem_key))''')
    conn.execute('''CREATE TABLE IF NOT EXISTS evalvo_outbox (
        message_id text PRIMARY KEY, message_type text NOT NULL, envelope jsonb NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(), sent_at timestamptz)''')
    conn.execute('''CREATE TABLE IF NOT EXISTS evalvo_inbox (
        consumer text NOT NULL, message_id text NOT NULL,
        received_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY (consumer, message_id))''')


def idempotent(conn, *, actor_id: str, operation: str, key: str, payload, create: Callable):
    """Serialize concurrent uses of the same key via a transaction advisory lock.

    create(conn) returns a JSON-serializable response (including the original ID).
    It must not commit, and must write domain changes/outbox via this connection.
    Caller owns the transaction (READ COMMITTED). Exceptions must roll it back.
    """
    validate_key(key)
    digest = fingerprint(payload)
    scope = canonical_json([actor_id, operation, key])
    conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))', (scope,))
    params = (actor_id, operation, key)
    conn.execute('DELETE FROM evalvo_idempotency WHERE actor_id=%s AND operation=%s AND idem_key=%s AND expires_at <= now()', params)
    row = conn.execute('SELECT fingerprint, response FROM evalvo_idempotency WHERE actor_id=%s AND operation=%s AND idem_key=%s', params).fetchone()
    if row:
        if row[0] != digest:
            raise ApiError(409, 'IDEMPOTENCY_CONFLICT', 'Rovnaký kľúč už bol použitý pre iný obsah.')
        return row[1]
    result = create(conn)
    conn.execute('''INSERT INTO evalvo_idempotency (actor_id, operation, idem_key, fingerprint, response, expires_at)
        VALUES (%s,%s,%s,%s,%s::jsonb,clock_timestamp() + interval '24 hours')''', (*params, digest, canonical_json(result)))
    return result


def enqueue(conn, message):
    """Insert an envelope into the outbox in the same transaction as the domain work."""
    conn.execute('INSERT INTO evalvo_outbox (message_id, message_type, envelope) VALUES (%s,%s,%s::jsonb)',
                 (message.message_id, message.message_type, message.model_dump_json()))


def publish_one(conn, publish: Callable) -> bool:
    """Relay one pending message. publish(type, envelope) must confirm delivery or raise.

    Call in a transaction. A crash between broker confirm and commit can replay the
    message; consumers must deduplicate. No background loop is created here.
    """
    row = conn.execute('''SELECT message_id, message_type, envelope FROM evalvo_outbox
        WHERE sent_at IS NULL ORDER BY created_at, message_id LIMIT 1 FOR UPDATE SKIP LOCKED''').fetchone()
    if row is None:
        return False
    message_id, message_type, envelope = row
    publish(message_type, envelope)
    conn.execute('UPDATE evalvo_outbox SET sent_at=now() WHERE message_id=%s', (message_id,))
    return True


def consume_once(conn, *, consumer: str, message, handle: Callable) -> bool:
    """Dedup and persist short DB effects atomically; ack broker after commit.

    Future workers must also deduplicate execution IDs at the domain level, because
    separate messages can request the same execution. This is not a GPU job runner.
    """
    row = conn.execute('INSERT INTO evalvo_inbox (consumer, message_id) VALUES (%s,%s) ON CONFLICT DO NOTHING RETURNING message_id',
                       (consumer, message.message_id)).fetchone()
    if row is None:
        return False
    handle(conn, message)
    return True
