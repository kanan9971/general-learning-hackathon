from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .errors import install_error_handlers
from .routers import account, daily, dev_fixtures, drills, health, markets, pitch, portfolio, quiz, roadmap, tutor


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="DeskReady API", version=settings.app_version)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins.split(","),
        allow_methods=["*"],
        allow_headers=["*"],
    )
    install_error_handlers(app)
    app.include_router(health.router)
    app.include_router(account.router)
    app.include_router(tutor.router)
    app.include_router(quiz.router)
    app.include_router(markets.router)
    app.include_router(roadmap.router)
    app.include_router(daily.router)
    app.include_router(portfolio.router)
    app.include_router(drills.router)
    app.include_router(pitch.router)
    if settings.dev_fixtures:
        app.include_router(dev_fixtures.router)
    return app


app = create_app()
