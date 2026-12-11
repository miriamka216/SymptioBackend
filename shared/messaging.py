"""Message envelope and confirmed RabbitMQ publication; payloads are domain-owned."""
import os
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field, AwareDatetime

from shared.contracts import utc_now
from shared.storage import canonical_json

MessageType = Literal[
    'model.download.requested', 'model.download.progress', 'model.download.completed', 'model.download.failed',
    'training.requested', 'training.cancel.requested', 'training.progress', 'training.completed', 'training.failed', 'training.cancelled',
    'runtime.inference.requested', 'provider.inference.requested', 'inference.completed', 'inference.requires_tool_results', 'inference.failed',
]
EXCHANGE = 'evalvo.events.v1'


class Message(BaseModel):
    message_id: str = Field(default_factory=lambda: 'msg_' + uuid4().hex, min_length=1)
    message_type: MessageType
    execution_id: str = Field(min_length=1)
    actor_id: str = Field(min_length=1)
    request_id: str = Field(min_length=1)
    occurred_at: AwareDatetime = Field(default_factory=utc_now)
    version: Literal[1] = 1
    payload: dict[str, Any]


def publish_confirmed(message_type: str, envelope: dict, *, exchange: str = EXCHANGE):
    """One confirmed publish. Queues/bindings must exist before calling this.

    mandatory=True rejects unroutable messages instead of silently losing them.
    Service-specific queues and consumers are introduced with domain patches.
    """
    import pika
    message = Message.model_validate(envelope)
    if message.message_type != message_type:
        raise ValueError('Message type mismatch')
    connection = pika.BlockingConnection(pika.ConnectionParameters(
        host=os.environ['BROKER_HOST'], port=int(os.getenv('BROKER_PORT', '5672')),
        credentials=pika.PlainCredentials(os.environ['BROKER_USER'], os.environ['BROKER_PASSWORD']),
        connection_attempts=1, socket_timeout=5, stack_timeout=10, blocked_connection_timeout=5,
    ))
    try:
        channel = connection.channel()
        channel.exchange_declare(exchange=exchange, exchange_type='topic', durable=True)
        channel.confirm_delivery()
        channel.basic_publish(exchange=exchange, routing_key=message_type,
                              body=canonical_json(envelope).encode(), mandatory=True,
                              properties=pika.BasicProperties(content_type='application/json', delivery_mode=2,
                                  message_id=message.message_id, type=message_type))
    finally:
        connection.close()
