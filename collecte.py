"""Export de toutes les stations, sans pagination des premiers résultats."""
import io
import logging
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import polars as pl
import requests

from comparaison import SnapshotInvalide, valider

URL = "https://opendata.paris.fr/api/explore/v2.1/catalog/datasets/velib-disponibilite-en-temps-reel/exports/csv"
RECORDS_URL = URL.replace("/exports/csv", "/records")


def lire_records() -> pl.DataFrame:
    """Repli Paris Data : les exports peuvent omettre les champs statiques.

    On reprend alors TOUT le relevé via records, pas seulement ses positions.
    Le tri fixe et les contrôles empêchent de sauvegarder une pagination tronquée.
    """
    lignes = []
    total = None
    while total is None or len(lignes) < total:
        reponse = requests.get(RECORDS_URL, params={"limit": 100, "offset": len(lignes), "order_by": "stationcode"}, timeout=(10, 45))
        reponse.raise_for_status()
        contenu = reponse.json()
        total = contenu["total_count"]
        page = contenu["results"]
        if not page:
            raise SnapshotInvalide("Paris Data : pagination records incomplète ; snapshot non enregistré")
        for ligne in page:
            position = ligne.get("coordonnees_geo")
            if isinstance(position, dict):
                ligne["coordonnees_geo"] = f"{position['lat']}, {position['lon']}" if position.get("lat") is not None and position.get("lon") is not None else None
            lignes.append({k: (None if v is None else str(v)) for k, v in ligne.items()})
    if len(lignes) != total:
        raise SnapshotInvalide("Paris Data : taille records incohérente")
    return pl.DataFrame(lignes, infer_schema_length=None)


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
    frame = pl.read_csv(io.StringIO(reponse.content.decode("utf-8-sig")), separator=";", infer_schema=False)
    if "coordonnees_geo" in frame.columns and frame.height and frame.filter(
        pl.col("coordonnees_geo").is_not_null() & (pl.col("coordonnees_geo").str.strip_chars() != "")
    ).is_empty():
        logging.getLogger("velib").info("Export Paris Data sans positions : repli records paginé")
        frame = lire_records()
    instant = datetime.now(timezone.utc).isoformat()
    frame = frame.with_columns(pl.lit(instant).alias("collected_at"))
    # Paris Data peut publier une station sans nom : conserver sa ligne et son code.
    sans_nom = pl.col("name").is_null() | (pl.col("name").str.strip_chars() == "")
    nombre = frame.filter(sans_nom).height
    if nombre:
        logging.getLogger("velib").info("Paris Data : %s nom(s) absent(s), remplacement explicite", nombre)
        frame = frame.with_columns(pl.when(sans_nom)
            .then(pl.concat_str([pl.lit("Station Vélib’ "), pl.col("stationcode"), pl.lit(" (nom non renseigné)")]))
            .otherwise(pl.col("name")).alias("name"))
    # Conserver toutes les colonnes source, notamment duedate et les identifiants texte.
    frame = valider(frame, "réponse API")
    return ecrire_csv(frame, dossier, "snapshot")
