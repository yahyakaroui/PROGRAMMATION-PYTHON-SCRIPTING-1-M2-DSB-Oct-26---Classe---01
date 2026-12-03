"""Logique partagée CLI / HTTP, indépendante de FastAPI et d’Expo."""
import json
import math
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import polars as pl

from carte import fusionner
from collecte import collecter
from comparaison import lire_snapshot
from meteo import heures_snapshot, lire_meteo
from meteo_national import NationalIndisponible, couche_meteo, obtenir_national
from statistiques import calculer_statistiques


def ecrire_atomique(chemin: Path, contenu: str):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    temporaire = chemin.with_name(chemin.name + f".{uuid4().hex}.tmp")
    try:
        temporaire.write_text(contenu, encoding="utf-8")
        temporaire.replace(chemin)
    finally:
        temporaire.unlink(missing_ok=True)


class ServiceSnapshots:
    def __init__(self, racine: Path):
        self.racine = racine.resolve()
        self.manifestes = self.racine / "outputs" / "backend"
        self.national = Path(os.environ.get("METEOFRANCE_CSV_DIR", str(self.racine / "data" / "meteo" / "national"))).resolve()

    def chemin_snapshot(self, identifiant: str) -> Path:
        if not re.fullmatch(r"snapshot_[A-Za-z0-9_-]+", identifiant):
            raise FileNotFoundError("Identifiant de snapshot invalide")
        chemin = self.racine / "data" / f"{identifiant}.csv"
        if not chemin.is_file():
            raise FileNotFoundError("Snapshot introuvable")
        return chemin

    def lire(self, identifiant: str):
        self.chemin_snapshot(identifiant)
        chemin = self.manifestes / f"{identifiant}.json"
        if not chemin.exists():
            raise FileNotFoundError("Snapshot non enrichi")
        return json.loads(chemin.read_text(encoding="utf-8"))

    def latest(self):
        resultats = []
        for p in self.manifestes.glob("snapshot_*.json"):
            try:
                r = self.lire(p.stem)
                if r["state"] in ("termine", "meteo_indisponible"):
                    resultats.append(r)
            except (OSError, ValueError, KeyError):
                continue
        if not resultats:
            raise FileNotFoundError("Aucun snapshot réussi. Lancez une collecte.")
        return max(resultats, key=lambda r: r["collected_at"])

    def traiter(self, snapshot: Path | None = None, rayon_km=10.0, fichier_meteo: Path | None = None, progression=None):
        if not math.isfinite(rayon_km) or rayon_km <= 0:
            raise ValueError("Rayon strictement positif et fini attendu")
        signaler = progression or (lambda state, sid: None)
        signaler("collecte_en_cours" if snapshot is None else "enrichissement_en_cours", None)
        snapshot = snapshot or collecter(self.racine / "data")
        if snapshot.resolve().parent != self.racine / "data":
            raise ValueError("Le snapshot à enrichir doit se trouver dans data/")
        self.chemin_snapshot(snapshot.stem)
        signaler("enrichissement_en_cours", snapshot.stem)
        velib = lire_snapshot(snapshot)
        heures = heures_snapshot(velib)
        frames, chemins, messages = [], [], []
        postes_locaux = False
        code = http_status = gateway_code = None
        for cible in heures:
            try:
                frame, chemin = obtenir_national(cible, self.national, fichier_meteo)
                frames.append(frame)
                chemins.append(str(chemin.resolve()))
                postes_locaux = postes_locaux or chemin.name.startswith('dpobs_postes_')
            except NationalIndisponible as exc:
                messages.append(str(exc))
                code, http_status = exc.code, exc.http_status
                gateway_code = exc.gateway_code
        meteo = pl.concat(frames) if frames else lire_meteo([])
        resultat = fusionner(velib, meteo, rayon_km)
        positionnees = resultat.filter(pl.col("velib_lat").is_not_null()).height
        associees = resultat.filter(pl.col("meteo_statut") == "ok").height
        if not positionnees:
            messages.append("Aucun emplacement Vélib’ valide dans ce relevé : aucune borne ne peut être placée. Toutes restent dans le CSV.")
        elif positionnees < velib.height:
            messages.append(f"{velib.height - positionnees} borne(s) sans coordonnées, conservées dans le CSV.")
        state = "meteo_indisponible" if code else "termine"
        if postes_locaux:
            messages.append(f"Météo réelle via Observations par station : {meteo['geo_id_insee'].n_unique()} poste(s) disponible(s) parmi Montsouris, Le Bourget et Orly. Couverture locale limitée au rayon de {rayon_km:g} km. Paquet national refusé : HTTP 403, code 900908 ; repli sur DPObs/v2 autorisé.")
        r = {"id": snapshot.stem, "state": state, "collected_at": velib["collected_at"][0], "weather_hours": heures,
             "enriched_at": datetime.now(timezone.utc).isoformat(),
             "rayon_km": rayon_km, "velib_count": velib.height, "located_count": positionnees,
             "matched_count": associees, "unmatched_count": velib.height - associees,
             "weather_count": meteo["geo_id_insee"].n_unique(), "weather_located_count": len(couche_meteo(meteo)),
             "message": " ".join(messages) if messages else "Collecte et enrichissement terminés. Météo observée au poste voisin.",
             "weather_error_code": code, "weather_http_status": http_status,
             "weather_gateway_code": gateway_code,
             "weather_scope": "postes_locaux" if postes_locaux else "national" if frames else None,
             "csv_url": f"/snapshots/{snapshot.stem}/csv", "map_url": f"/map/{snapshot.stem}",
             "_weather_files": list(dict.fromkeys(chemins))}
        # Un seul fichier fusionné par snapshot ; un nouvel essai remplace atomiquement celui-ci.
        ecrire_atomique(self.csv_path(snapshot.stem), resultat.write_csv())
        ecrire_atomique(self.manifestes / f"{snapshot.stem}.json", json.dumps(r, ensure_ascii=False))
        return r

    def csv_path(self, identifiant):
        self.chemin_snapshot(identifiant)
        return self.racine / "outputs" / "enrichis" / f"velib_meteo_{identifiant.removeprefix('snapshot_')}.csv"

    def couches(self, identifiant):
        r = self.lire(identifiant)
        frame = pl.read_csv(self.csv_path(identifiant), schema_overrides={"stationcode": pl.String, "meteo_station_id": pl.String})
        champs = ["stationcode", "name", "velib_lat", "velib_lon", "numbikesavailable", "collected_at", "meteo_statut",
                  "meteo_station_id", "meteo_station_nom", "distance_km", "validity_time", "temperature_c", "humidite_pct", "vent_kmh", "precipitations_mm"]
        bornes = frame.filter(pl.col("velib_lat").is_not_null()).select(champs).to_dicts()
        meteo = lire_meteo([Path(p) for p in r["_weather_files"]]) if r["_weather_files"] else lire_meteo([])
        meteo = meteo.filter(pl.col("validity_time").is_in(r["weather_hours"]))
        return {"snapshot_id": identifiant, "velib": bornes, "meteo": couche_meteo(meteo)}

    def statistiques(self, identifiant):
        r = self.lire(identifiant)
        # Lecture complète : les bornes sans coordonnées participent aussi aux KPI.
        # L'écriture atomique du CSV garantit une seule version des lignes par lecture.
        frame = pl.read_csv(self.csv_path(identifiant), infer_schema=False)
        return {"snapshot_id": identifiant, "collected_at": r["collected_at"],
                "enriched_at": r.get("enriched_at", ""),
                **calculer_statistiques(frame.iter_rows(named=True))}
