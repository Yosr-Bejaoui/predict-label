"""FastAPI application entrypoint."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_cors_origins


def create_app(steps=None, store=None) -> FastAPI:
    """Create and configure the FastAPI application."""
    application = FastAPI(title="Predict-Label API")

    application.add_middleware(
        CORSMiddleware,
        allow_origins=get_cors_origins(),
        allow_methods=["GET", "POST"],
        allow_credentials=False,
    )

    application.state.steps = steps
    application.state.store = store

    @application.get("/health")
    def health():
        return {"status": "ok"}

    return application


app = create_app()
