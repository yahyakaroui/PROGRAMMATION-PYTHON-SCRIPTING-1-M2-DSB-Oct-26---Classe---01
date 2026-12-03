from contextlib import asynccontextmanager
from pathlib import Path
import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.jobs import Travaux
from backend.routes import routes
from services import ServiceSnapshots


def creer_application(racine: Path | None = None):
    service = ServiceSnapshots(racine or Path(__file__).resolve().parents[1])
    jobs = Travaux(service)

    @asynccontextmanager
    async def vie(app):
        dossier_logs = service.racine / "logs"
        dossier_logs.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(dossier_logs / "backend.log", encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger = logging.getLogger("alerte_backend")
        logger.setLevel(logging.INFO)
        logger.addHandler(handler)
        try:
            yield
        finally:
            jobs.pool.shutdown(wait=True)
            logger.removeHandler(handler)
            handler.close()

    app = FastAPI(title="L’Alerte Vélib’", version="1.0.0", lifespan=vie)
    app.state.service = service
    app.state.jobs = jobs
    app.include_router(routes)
    app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")

    @app.exception_handler(FileNotFoundError)
    async def absent(request: Request, exc: FileNotFoundError):
        return JSONResponse(status_code=404, content={"detail": "Snapshot ou fichier indisponible."})

    @app.exception_handler(Exception)
    async def erreur(request: Request, exc: Exception):
        return JSONResponse(status_code=500, content={"detail": "Erreur locale de préparation des données. Le dernier résultat réussi est conservé."})

    return app


app = creer_application()
