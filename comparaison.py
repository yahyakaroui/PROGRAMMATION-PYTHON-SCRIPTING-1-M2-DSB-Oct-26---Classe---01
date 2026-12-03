"""Lecture stricte et jointure des relevés, indépendamment de leur ordre."""
import csv
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import polars as pl

COLONNES = {"stationcode", "name", "numbikesavailable", "collected_at"}


class SnapshotInvalide(ValueError):
    """Le fichier ne permet pas une comparaison fiable."""


def valider(frame: pl.DataFrame, origine: str) -> pl.DataFrame:
    manquantes = COLONNES - set(frame.columns)
    if manquantes:
        raise SnapshotInvalide(f"{origine} : colonnes manquantes : {', '.join(sorted(manquantes))}")
    if frame.is_empty():
        raise SnapshotInvalide(f"{origine} : relevé vide")
    ids = frame.get_column("stationcode").to_list()
    if any(x is None or not x.strip() or x != x.strip() for x in ids):
        raise SnapshotInvalide(f"{origine} : identifiant vide ou entouré d'espaces")
    if len(set(ids)) != len(ids):
        raise SnapshotInvalide(f"{origine} : identifiant dupliqué")
    nombres = []
    for ligne in frame.iter_rows(named=True):
        if not ligne["name"] or not ligne["name"].strip():
            raise SnapshotInvalide(f"{origine} : nom manquant pour {ligne['stationcode']}")
        valeur = ligne["numbikesavailable"]
        # Une cellule vide reste manquante : elle ne devient jamais zéro.
        if valeur is None or not valeur.strip():
            nombres.append(None)
        elif not valeur.isascii() or not valeur.isdecimal():
            raise SnapshotInvalide(f"{origine} : nombre de vélos invalide pour {ligne['stationcode']} : {valeur!r}")
        else:
            nombre = int(valeur)
            if nombre > 2**63 - 1:
                raise SnapshotInvalide(f"{origine} : nombre de vélos trop grand")
            nombres.append(nombre)
        for champ in ("collected_at", "duedate"):
            date = ligne.get(champ)
            if champ == "duedate" and not date:
                continue
            try:
                instant = datetime.fromisoformat(date or "")
                if instant.utcoffset() is None:
                    raise ValueError("fuseau absent")
            except (ValueError, TypeError) as exc:
                raise SnapshotInvalide(f"{origine} : {champ} invalide ou sans fuseau") from exc
    return frame.with_columns(pl.Series("numbikesavailable", nombres, dtype=pl.Int64))


def lire_snapshot(chemin: Path) -> pl.DataFrame:
    try:
        # Vérifier aussi les doublons d'en-tête et les lignes tronquées.
        with chemin.open(encoding="utf-8-sig", newline="") as fichier:
            lecteur = csv.reader(fichier, strict=True)
            entetes = next(lecteur, [])
            if not entetes or len(set(entetes)) != len(entetes):
                raise SnapshotInvalide(f"{chemin} : en-têtes absents ou dupliqués")
            if any(len(ligne) != len(entetes) for ligne in lecteur):
                raise SnapshotInvalide(f"{chemin} : ligne CSV de longueur incorrecte")
        frame = pl.read_csv(chemin, infer_schema=False)
        return valider(frame, str(chemin))
    except (OSError, UnicodeError, csv.Error, pl.exceptions.PolarsError) as exc:
        raise SnapshotInvalide(f"Impossible de lire {chemin} : {exc}") from exc


@dataclass
class Comparaison:
    alertes: pl.DataFrame
    non_comparables: pl.DataFrame
    nombre_comparees: int


def comparer(ancien: pl.DataFrame, recent: pl.DataFrame) -> Comparaison:
    # Revalider même pour les appelants qui ne passent pas par lire_snapshot.
    ancien = valider(ancien.with_columns(pl.col("numbikesavailable").cast(pl.String)), "ancien")
    recent = valider(recent.with_columns(pl.col("numbikesavailable").cast(pl.String)), "récent")

    def preparer(frame: pl.DataFrame, suffixe: str) -> pl.DataFrame:
        if "duedate" not in frame.columns:
            frame = frame.with_columns(pl.lit(None, dtype=pl.String).alias("duedate"))
        return frame.select("stationcode", "name", "numbikesavailable", "collected_at", "duedate").rename(
            {col: f"{col}_{suffixe}" for col in ("name", "numbikesavailable", "collected_at", "duedate")}
        ).with_columns(pl.lit(True).alias(f"present_{suffixe}"))

    jointure = preparer(ancien, "avant").join(
        preparer(recent, "apres"), on="stationcode", how="full", coalesce=True, validate="1:1"
    ).sort("stationcode")
    jointure = jointure.with_columns(
        pl.when(pl.col("present_avant").is_null()).then(pl.lit("absente du relevé ancien"))
        .when(pl.col("present_apres").is_null()).then(pl.lit("absente du relevé récent"))
        .when(pl.col("numbikesavailable_avant").is_null() | pl.col("numbikesavailable_apres").is_null())
        .then(pl.lit("nombre de vélos manquant")).otherwise(pl.lit(None, dtype=pl.String)).alias("motif")
    )
    comparables = jointure.filter(pl.col("motif").is_null())
    alertes = comparables.filter((pl.col("numbikesavailable_avant") > 0) & (pl.col("numbikesavailable_apres") == 0))
    colonnes = ["stationcode", "name_apres", "numbikesavailable_avant", "numbikesavailable_apres",
                "collected_at_avant", "collected_at_apres", "duedate_avant", "duedate_apres"]
    return Comparaison(alertes.select(colonnes), jointure.filter(pl.col("motif").is_not_null()).select("stationcode", "motif"), comparables.height)
