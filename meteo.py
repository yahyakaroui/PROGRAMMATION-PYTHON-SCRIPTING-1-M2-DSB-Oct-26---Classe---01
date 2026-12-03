"""Observations DPObs horaires : téléchargement et lecture des exports Postman."""
import csv
import io
import math
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import polars as pl
import requests

URL = "https://public-api.meteofrance.fr/public/DPObs/v2/station/horaire"
POSTES = {"75114001": "Paris–Montsouris", "95088001": "Le Bourget", "91027002": "Orly"}
REQUIS = {"geo_id_insee", "lat", "lon", "validity_time"}
MESURES = ("t", "u", "ff", "rr1")


class MeteoInvalide(ValueError):
    """Données météo ou configuration inutilisables."""


def utc(valeur: str) -> datetime:
    try:
        date = datetime.fromisoformat(valeur.strip())
        if date.utcoffset() is None:
            raise ValueError("fuseau absent")
        return date.astimezone(timezone.utc)
    except (ValueError, TypeError, AttributeError) as exc:
        raise MeteoInvalide(f"Date invalide ou sans fuseau : {valeur!r}") from exc


def heure(valeur: str) -> str:
    return utc(valeur).replace(minute=0, second=0, microsecond=0).isoformat()


def heures_snapshot(frame: pl.DataFrame) -> list[str]:
    return sorted({heure(v) for v in frame["collected_at"].to_list()})


def _lire_texte(texte: str, origine: str) -> pl.DataFrame:
    try:
        lignes = list(csv.reader(io.StringIO(texte.lstrip("\ufeff")), delimiter=";", strict=True))
        entetes = lignes[0] if lignes else []
        if not REQUIS.issubset(entetes) or len(set(entetes)) != len(entetes):
            raise MeteoInvalide(f"{origine} : CSV météo attendu avec séparateur ';' et colonnes {sorted(REQUIS)}")
        if any(len(ligne) != len(entetes) for ligne in lignes[1:] if ligne):
            raise MeteoInvalide(f"{origine} : ligne CSV tronquée")
        frame = pl.read_csv(io.StringIO(texte.lstrip("\ufeff")), separator=";", infer_schema=False,
                            null_values=["null", "NULL", "mq", ""])
        if frame.is_empty():
            raise MeteoInvalide(f"{origine} : aucune observation")
        if any(not v or not v.strip() for v in frame["geo_id_insee"].to_list()):
            raise MeteoInvalide(f"{origine} : identifiant météo absent")
        for nom in MESURES:
            if nom not in frame.columns:
                frame = frame.with_columns(pl.lit(None, dtype=pl.String).alias(nom))
        frame = frame.select("geo_id_insee", "lat", "lon", "validity_time", *MESURES)
        return frame.with_columns(
            pl.col("geo_id_insee").str.strip_chars(),
            pl.Series("validity_time", [utc(v).isoformat() for v in frame["validity_time"].to_list()]),
            pl.lit(origine).alias("meteo_source"),
        )
    except (csv.Error, pl.exceptions.PolarsError) as exc:
        raise MeteoInvalide(f"{origine} : CSV météo mal formé") from exc


def lire_meteo(chemins: list[Path]) -> pl.DataFrame:
    fichiers = []
    for chemin in chemins:
        if chemin.is_dir():
            fichiers.extend(sorted(p for p in chemin.iterdir() if p.suffix.lower() == ".csv"))
        elif chemin.is_file():
            fichiers.append(chemin)
        else:
            raise MeteoInvalide(f"Fichier ou dossier météo introuvable : {chemin}")
    frames = [_lire_texte(p.read_text(encoding="utf-8-sig"), str(p)) for p in sorted(set(fichiers))]
    if not frames:
        return pl.DataFrame(schema={c: pl.String for c in ["geo_id_insee", "lat", "lon", "validity_time", *MESURES, "meteo_source"]})
    frame = pl.concat(frames)
    # Des copies identiques sont acceptées ; des mesures contradictoires sont refusées.
    valeurs = [c for c in frame.columns if c != "meteo_source"]
    frame = frame.unique(subset=valeurs, keep="first", maintain_order=True)
    if frame.select(pl.struct("geo_id_insee", "validity_time").is_duplicated().any()).item():
        raise MeteoInvalide("Observations contradictoires pour un même poste et une même heure ; ne gardez qu'un export.")
    return frame


def nombre(valeur):
    try:
        resultat = float(str(valeur).strip().replace(",", "."))
        return resultat if math.isfinite(resultat) else None
    except (ValueError, TypeError):
        return None


def telecharger(heures: list[str], dossier: Path, postes=None, cle: str | None = None) -> list[Path]:
    instants = sorted({heure(v) for v in heures})
    aide = "Utilisez un CSV déjà téléchargé : main.py carte SNAPSHOT --meteo data/meteo ; ou prenez un nouveau snapshot : main.py snapshot."
    if any(utc(v) < datetime.now(timezone.utc) - timedelta(hours=24) for v in instants):
        raise MeteoInvalide("Relevé trop ancien : l'API Observations conserve 24 heures. " + aide)
    cle = cle or os.environ.get("METEOFRANCE_API_KEY")
    if not cle:
        raise MeteoInvalide("Variable METEOFRANCE_API_KEY absente. Les CSV Postman s'utilisent sans clé avec carte --meteo data/meteo.")
    identifiants = list(dict.fromkeys(postes or POSTES))
    if any(not p.isascii() or not p.isdigit() or len(p) != 8 for p in identifiants):
        raise MeteoInvalide("Un identifiant de poste doit contenir 8 chiffres.")
    dossier.mkdir(parents=True, exist_ok=True)
    chemins = []
    for instant in instants:
        for poste in identifiants:
            # Ne jamais propager corps de réponse ou exception réseau : ils peuvent contenir des secrets.
            try:
                reponse = requests.get(URL, params={"id_station": poste, "date": instant.replace("+00:00", "Z"), "format": "csv"},
                                       headers={"apikey": cle}, timeout=(10, 45), allow_redirects=False)
            except requests.RequestException:
                raise MeteoInvalide(f"Échec réseau Météo-France pour {poste}. Réessayez ou utilisez vos CSV Postman.") from None
            if reponse.status_code != 200:
                raise MeteoInvalide(f"Météo-France HTTP {reponse.status_code} pour {poste} à {instant}. Vérifiez la clé, la disponibilité (publication parfois différée) et la rétention de 24 h. " + aide)
            try:
                texte = reponse.content.decode("utf-8-sig")
                frame = _lire_texte(texte, "réponse Météo-France")
                if set(frame["geo_id_insee"].to_list()) != {poste} or set(frame["validity_time"].to_list()) != {instant}:
                    raise MeteoInvalide("Le poste ou validity_time renvoyé ne correspond pas à la demande ; fichier non enregistré.")
            except (UnicodeError, MeteoInvalide):
                raise MeteoInvalide(f"Réponse météo absente, invalide ou d'une autre heure pour {poste} à {instant}. Réessayez après publication ou utilisez vos CSV Postman.") from None
            date = utc(instant).strftime("%Y%m%dT%H%M%SZ")
            chemin = dossier / f"meteo_{poste}_{date}_{uuid4().hex[:8]}.csv"
            with chemin.open("x", encoding="utf-8", newline="") as fichier:
                fichier.write(texte)
            chemins.append(chemin)
    return chemins
