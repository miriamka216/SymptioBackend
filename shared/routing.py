"""Public route allowlist from Zadanie 1 / ENDPOINTY.md."""
import re

ROUTES = (
    ('GET', '/api/v1/hardware', 'model-service'),
    ('GET', '/api/v1/model-catalog', 'model-service'),
    ('GET', '/api/v1/model-catalog/{catalog_model_id}', 'model-service'),
    ('GET', '/api/v1/model-catalog/{catalog_model_id}/variants', 'model-service'),
    ('GET', '/api/v1/model-catalog/{catalog_model_id}/variants/{variant_id}/compatibility', 'model-service'),
    ('POST', '/api/v1/model-downloads', 'model-service'),
    ('GET', '/api/v1/model-downloads/{download_id}', 'model-service'),
    ('GET', '/api/v1/models', 'model-service'),
    ('GET', '/api/v1/models/{model_id}', 'model-service'),
    ('DELETE', '/api/v1/models/{model_id}', 'model-service'),
    ('POST', '/api/v1/files', 'file-service'),
    ('GET', '/api/v1/files/{file_id}/content', 'file-service'),
    ('POST', '/api/v1/fine-tuning/jobs', 'training-service'),
    ('GET', '/api/v1/fine-tuning/jobs', 'training-service'),
    ('GET', '/api/v1/fine-tuning/jobs/{job_id}', 'training-service'),
    ('PATCH', '/api/v1/fine-tuning/jobs/{job_id}', 'training-service'),
    ('POST', '/api/v1/fine-tuning/jobs/{job_id}/start', 'training-service'),
    ('POST', '/api/v1/fine-tuning/jobs/{job_id}/cancel', 'training-service'),
    ('GET', '/api/v1/fine-tuning/jobs/{job_id}/metrics', 'training-service'),
    ('GET', '/api/v1/fine-tuning/jobs/{job_id}/result', 'training-service'),
    ('GET', '/api/v1/providers', 'provider-service'),
    ('POST', '/api/v1/provider-connections', 'provider-service'),
    ('GET', '/api/v1/provider-connections', 'provider-service'),
    ('GET', '/api/v1/provider-connections/{connection_id}', 'provider-service'),
    ('PATCH', '/api/v1/provider-connections/{connection_id}', 'provider-service'),
    ('DELETE', '/api/v1/provider-connections/{connection_id}', 'provider-service'),
    ('POST', '/api/v1/provider-connections/{connection_id}/test', 'provider-service'),
    ('GET', '/api/v1/provider-connections/{connection_id}/models', 'provider-service'),
    ('GET', '/api/v1/models/{model_id}/pricing', 'provider-service'),
    ('POST', '/api/v1/conversations', 'chat-service'),
    ('GET', '/api/v1/conversations', 'chat-service'),
    ('GET', '/api/v1/conversations/{conversation_id}', 'chat-service'),
    ('GET', '/api/v1/conversations/{conversation_id}/messages', 'chat-service'),
    ('POST', '/api/v1/generations', 'chat-service'),
    ('GET', '/api/v1/generations/{generation_id}', 'chat-service'),
    ('POST', '/api/v1/generations/{generation_id}/tool-results', 'chat-service'),
    ('GET', '/api/v1/conversations/{conversation_id}/usage', 'chat-service'),
)


def resolve_route(method: str, path: str) -> str | None:
    for verb, template, service in ROUTES:
        pattern = re.sub(r"\\\{[^}]+\\\}", r"[^/]+", re.escape(template))
        if verb == method and re.fullmatch(pattern, path):
            return service
    return None
