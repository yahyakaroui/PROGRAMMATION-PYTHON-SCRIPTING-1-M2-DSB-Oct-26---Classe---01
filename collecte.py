"""Export de toutes les stations, sans pagination des premiers résultats."""
import io
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import polars as pl
import requests

from comparaison import valider

URL = "https://opendata.paris.fr/api/explore/v2.1/catalog/datasets/velib-disponibilite-en-temps-reel/exports/csv"


def chemin_unique(dossier: Path, prefixe: str) -> Path:
    dossier.mkdir(parents=True, exist_ok=True)
    date = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    return dossier / f"{prefixe}_{date}_{uuid4().hex[:8]}.csv"


def ecrire_csv(frame: pl.DataFrame, dossier: Path, prefixe: str) -> Path:
    chemin = chemin_unique(dossier, prefixe)
    # Le mode x interdit d'écraser un fichier, même en cas de collision.
    with chemin.open("x", encoding="utf-8", newline="") as fichier:
        frame.write_csv(fichier)
    return chemin


def collecter(dossier: Path) -> Path:
    reponse = requests.get(URL, params={"limit": -1, "use_labels": "false", "delimiter": ";"}, timeout=(10, 45))
    reponse.raise_for_status()
    instant = datetime.now(timezone.utc).isoformat()
    frame = pl.read_csv(io.StringIO(reponse.content.decode("utf-8-sig")), separator=";", infer_schema=False)
    frame = frame.with_columns(pl.lit(instant).alias("collected_at"))
    # Conserver toutes les colonnes source, notamment duedate et les identifiants texte.
    frame = valider(frame, "réponse API")
    return ecrire_csv(frame, dossier, "snapshot")
