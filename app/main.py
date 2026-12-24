"""The API."""

from fastapi import FastAPI
from fastapi.responses import RedirectResponse


def create_app() -> FastAPI:
    app = FastAPI(title="Sunrise Repairs booking API")

    @app.get("/", include_in_schema=False)
    def home() -> RedirectResponse:
        return RedirectResponse("/docs")

    return app
