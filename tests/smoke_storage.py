"""Run inside model-service with Docker Compose. Uses isolated temporary test resources."""
import os
from uuid import uuid4

import pika
import psycopg
from psycopg import sql

from shared.api import ApiError
from shared.messaging import Message, publish_confirmed
from shared.storage import ensure_tables, idempotent, enqueue, publish_one, consume_once

suffix = uuid4().hex
schema = 'patch01_test_' + suffix
exchange = 'evalvo.test.' + suffix


def db():
    return psycopg.connect(host=os.environ['DB_HOST'], port=int(os.getenv('DB_PORT', '5432')),
        dbname=os.environ['DB_NAME'], user=os.environ['DB_USER'], password=os.environ['DB_PASSWORD'])


def broker():
    return pika.BlockingConnection(pika.ConnectionParameters(host=os.environ['BROKER_HOST'],
        port=int(os.getenv('BROKER_PORT', '5672')), credentials=pika.PlainCredentials(
            os.environ['BROKER_USER'], os.environ['BROKER_PASSWORD']), socket_timeout=5,
        stack_timeout=10, blocked_connection_timeout=5))


with db() as conn:
    # The entire schema is rolled back, including temporary test data.
    conn.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
    conn.execute(sql.SQL('SET LOCAL search_path TO {}').format(sql.Identifier(schema)))
    ensure_tables(conn)
    conn.execute('CREATE TABLE test_effect (id text PRIMARY KEY)')
    message = Message(message_type='model.download.requested', execution_id='test_execution',
        actor_id='test_actor', request_id='req_test', payload={'file_id': 'file_test'})
    calls = []

    def create(c):
        calls.append(True)
        c.execute('INSERT INTO test_effect VALUES (%s)', ('test_execution',))
        enqueue(c, message)
        return {'download_id': 'dl_test'}

    args = dict(actor_id='test_actor', operation='POST /api/v1/model-downloads', key='test-key')
    assert idempotent(conn, **args, payload={'a': 1}, create=create) == {'download_id': 'dl_test'}
    assert idempotent(conn, **args, payload={'a': 1}, create=create) == {'download_id': 'dl_test'}
    assert len(calls) == 1
    try:
        idempotent(conn, **args, payload={'a': 2}, create=create)
    except ApiError as e:
        assert e.status == 409 and e.code == 'IDEMPOTENCY_CONFLICT'
    else:
        raise AssertionError('Expected conflict')

    b = broker()
    try:
        ch = b.channel()
        ch.exchange_declare(exchange=exchange, exchange_type='topic', durable=True)
        queue = ch.queue_declare(queue='', exclusive=True, auto_delete=True).method.queue
        ch.queue_bind(exchange=exchange, queue=queue, routing_key=message.message_type)
        assert publish_one(conn, lambda kind, env: publish_confirmed(kind, env, exchange=exchange))
        assert not publish_one(conn, lambda *_: None)
        method, _, body = ch.basic_get(queue=queue, auto_ack=False)
        assert method is not None, 'Expected one published message'
        received = Message.model_validate_json(body)
        assert received == message
        effects = []
        def handle(c, m):
            c.execute('INSERT INTO test_effect VALUES (%s)', ('consumer_effect',))
            effects.append(m.message_id)
        assert consume_once(conn, consumer='test', message=received, handle=handle)
        assert not consume_once(conn, consumer='test', message=received, handle=handle)
        assert effects == [message.message_id]
        ch.basic_ack(delivery_tag=method.delivery_tag)
    finally:
        try:
            if b.is_open and ch.is_open:
                ch.exchange_delete(exchange=exchange)
        finally:
            b.close()
    conn.rollback()
print('PASS: PostgreSQL idempotency, transactional outbox/inbox, RabbitMQ confirmed publish and deduplication')
