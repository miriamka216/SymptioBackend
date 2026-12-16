"""Model Service – katalóg modelov, sťahovanie a knižnica stiahnutých modelov (FR-001 až FR-004)."""

from shared.health import create_app

app = create_app("model-service")
