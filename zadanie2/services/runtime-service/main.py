"""Runtime Service – na zariadení sťahuje váhy modelov, spúšťa ich a zisťuje hardvér."""

from shared.health import create_app

app = create_app("runtime-service")
