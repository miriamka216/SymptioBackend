"""Spoločný základ každej služby: FastAPI aplikácia s kontrolou /healthz."""

from fastapi import FastAPI


def create_app(name: str) -> FastAPI:
    app = FastAPI(title=f"Evalvo | {name}", version="0.1.0")

    @app.get("/healthz", tags=["Infrastructure"])
    def healthz():
        return {"service": name, "status": "ok"}

    return app
