from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import FileResponse

from backend.schemas import Couches, CreationSnapshot, Snapshot, Statistiques, Travail
from meteo_national import source_cle

routes = APIRouter()


@routes.get("/health")
def health():
    return {"status": "ok", "service": "L’Alerte Vélib’", "meteo_key_source": source_cle()}


@routes.post("/snapshots", response_model=Travail, status_code=202)
def creer(request: Request, body: CreationSnapshot = CreationSnapshot(), idempotency_key: Annotated[str | None, Header(max_length=100)] = None):
    return request.app.state.jobs.demarrer(body.rayon_km, cle=idempotency_key)


@routes.get("/jobs/{job_id}", response_model=Travail)
def travail(job_id: str, request: Request):
    try:
        return request.app.state.jobs.lire(job_id)
    except KeyError:
        raise HTTPException(404, "Travail inconnu (backend redémarré ? Rechargez le dernier snapshot).") from None


@routes.get("/snapshots/latest", response_model=Snapshot)
def dernier(request: Request):
    return request.app.state.service.latest()


@routes.get("/snapshots/{snapshot_id}", response_model=Snapshot)
def snapshot(snapshot_id: str, request: Request):
    return request.app.state.service.lire(snapshot_id)


@routes.post("/snapshots/{snapshot_id}/enrich", response_model=Travail, status_code=202)
def reenrichir(snapshot_id: str, request: Request, body: CreationSnapshot = CreationSnapshot(), idempotency_key: Annotated[str | None, Header(max_length=100)] = None):
    return request.app.state.jobs.demarrer(body.rayon_km, snapshot_id, idempotency_key)


@routes.get("/snapshots/{snapshot_id}/layers", response_model=Couches)
def couches(snapshot_id: str, request: Request):
    return request.app.state.service.couches(snapshot_id)


@routes.get("/snapshots/{snapshot_id}/csv")
def csv(snapshot_id: str, request: Request):
    request.app.state.service.lire(snapshot_id)
    chemin = request.app.state.service.csv_path(snapshot_id)
    return FileResponse(chemin, media_type="text/csv", filename=chemin.name)


@routes.get("/snapshots/{snapshot_id}/stats", response_model=Statistiques)
def statistiques(snapshot_id: str, request: Request):
    return request.app.state.service.statistiques(snapshot_id)


@routes.get("/map/{snapshot_id}")
def carte(snapshot_id: str, request: Request):
    request.app.state.service.lire(snapshot_id)
    return FileResponse(Path(__file__).parent / "static" / "map.html", media_type="text/html", headers={"Cache-Control": "no-store"})


@routes.get("/map")
def carte_vide():
    return FileResponse(Path(__file__).parent / "static" / "map.html", media_type="text/html")
