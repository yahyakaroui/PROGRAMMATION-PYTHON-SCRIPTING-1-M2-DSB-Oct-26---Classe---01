"""Jointure horaire et géographique Polars, puis restitution Folium."""
import html
import math
from pathlib import Path

import folium
import polars as pl
from folium.plugins import MarkerCluster

from comparaison import lire_snapshot
from meteo import MeteoInvalide, POSTES, heure, lire_meteo, nombre

STATUTS = {
    "ok": "Observation associée",
    "coordonnees_invalides": "Coordonnées Vélib’ absentes ou invalides",
    "aucune_observation_horaire": "Aucun poste avec coordonnées valides à l’heure de collecte",
    "hors_rayon": "Aucun poste à l’heure demandée dans le rayon autorisé",
}


def coordonnees(valeur):
    morceaux = str(valeur).split(",")
    if len(morceaux) != 2:
        return {"velib_lat": None, "velib_lon": None}
    lat, lon = (nombre(v) for v in morceaux)
    if lat is None or lon is None or not -90 <= lat <= 90 or not -180 <= lon <= 180:
        lat = lon = None
    return {"velib_lat": lat, "velib_lon": lon}


def fusionner(velib: pl.DataFrame, meteo: pl.DataFrame, rayon_km=10.0, demonstration=False) -> pl.DataFrame:
    if not math.isfinite(rayon_km) or rayon_km <= 0:
        raise MeteoInvalide("Le rayon doit être un nombre positif fini.")
    positions = [coordonnees(v) for v in (velib["coordonnees_geo"].to_list() if "coordonnees_geo" in velib.columns else [None] * velib.height)]
    bornes = velib.with_row_index("_ligne").with_columns(
        pl.Series("velib_lat", [p["velib_lat"] for p in positions], dtype=pl.Float64),
        pl.Series("velib_lon", [p["velib_lon"] for p in positions], dtype=pl.Float64),
        pl.Series("heure_cible_utc", [heure(v) for v in velib["collected_at"].to_list()]),
    )
    postes = meteo.with_columns([
        pl.Series(c, [nombre(v) for v in meteo[c].to_list()], dtype=pl.Float64)
        for c in ("lat", "lon", "t", "u", "ff")
    ]).rename({"geo_id_insee": "meteo_station_id", "lat": "meteo_lat", "lon": "meteo_lon", "rr1": "rr1_brut"})
    postes = postes.with_columns(
        (pl.col("t") - 273.15).round(2).alias("temperature_c"),
        pl.col("u").alias("humidite_pct"),
        (pl.col("ff") * 3.6).round(2).alias("vent_kmh"),
        pl.Series("precipitations_mm", [v if v is not None and v >= 0 else None for v in (nombre(v) for v in postes["rr1_brut"].to_list())], dtype=pl.Float64),
        pl.col("meteo_station_id").replace_strict(POSTES, default=pl.col("meteo_station_id")).alias("meteo_station_nom"),
    ).drop("t", "u", "ff")
    postes = postes.filter(pl.col("meteo_lat").is_between(-90, 90) & pl.col("meteo_lon").is_between(-180, 180))
    # Seules les observations exactement à l'heure cible participent aux distances.
    candidats = bornes.select("_ligne", "velib_lat", "velib_lon", "heure_cible_utc").filter(pl.col("velib_lat").is_not_null()).join(
        postes, left_on="heure_cible_utc", right_on="validity_time", how="inner", coalesce=False)
    lat1, lat2 = pl.col("velib_lat").radians(), pl.col("meteo_lat").radians()
    dlat = lat2 - lat1
    dlon = (pl.col("meteo_lon") - pl.col("velib_lon")).radians()
    a = (dlat / 2).sin().pow(2) + lat1.cos() * lat2.cos() * (dlon / 2).sin().pow(2)
    candidats = candidats.with_columns((6371.0088 * 2 * a.clip(0, 1).sqrt().arcsin()).alias("distance_km"))
    champs = postes.columns + ["distance_km"]
    proches = candidats.filter(pl.col("distance_km") <= rayon_km).sort(
        ["_ligne", "distance_km", "meteo_station_id"]
    ).unique(subset="_ligne", keep="first", maintain_order=True).select("_ligne", *champs)
    heures_disponibles = postes["validity_time"].unique().to_list()
    resultat = bornes.join(proches, on="_ligne", how="left", validate="1:1").with_columns(
        pl.when(pl.col("velib_lat").is_null()).then(pl.lit("coordonnees_invalides"))
        .when(~pl.col("heure_cible_utc").is_in(heures_disponibles)).then(pl.lit("aucune_observation_horaire"))
        .when(pl.col("meteo_station_id").is_null()).then(pl.lit("hors_rayon"))
        .otherwise(pl.lit("ok")).alias("meteo_statut"),
        pl.lit(demonstration).alias("meteo_demonstration"),
    ).sort("_ligne").drop("_ligne")
    return resultat


def creer_carte(frame: pl.DataFrame, chemin: Path, rayon_km: float) -> int:
    visibles = frame.filter(pl.col("velib_lat").is_not_null() & pl.col("velib_lon").is_not_null())
    carte = folium.Map(location=[48.8566, 2.3522], zoom_start=11)
    groupe = MarkerCluster(name="Stations Vélib’").add_to(carte)

    def texte(v):
        return html.escape(str(v)) if v is not None else "non disponible"

    def mesure(v, unite):
        return f"{v:.1f}".replace(".", ",") + " " + unite if v is not None else "non disponible"

    for r in visibles.iter_rows(named=True):
        contenu = f"<b>{texte(r['name'])}</b><br>Identifiant : {texte(r['stationcode'])}<br>Vélos disponibles : {texte(r['numbikesavailable'])}<br>Collecte : {texte(r['collected_at'])}<br>"
        if r["meteo_statut"] == "ok":
            contenu += (
                f"Poste météo : {texte(r['meteo_station_nom'])} ({texte(r['meteo_station_id'])})<br>"
                f"Distance : {mesure(r['distance_km'], 'km')}<br>Observation : {texte(r['validity_time'])}<br>"
                f"Température : {mesure(r['temperature_c'], '°C')}<br>Humidité : {mesure(r['humidite_pct'], '%')}<br>"
                f"Vent : {mesure(r['vent_kmh'], 'km/h')}<br>Précipitations horaires : {mesure(r['precipitations_mm'], 'mm')}"
            )
        else:
            contenu += "<b>Météo indisponible</b><br>" + texte(STATUTS[r["meteo_statut"]])
        couleur = "red" if r["numbikesavailable"] == 0 else ("blue" if r["meteo_statut"] == "ok" else "gray")
        folium.Marker([r["velib_lat"], r["velib_lon"]], tooltip=html.escape(r["name"]),
                      popup=folium.Popup(contenu, max_width=420), icon=folium.Icon(color=couleur)).add_to(groupe)
    if visibles.height:
        carte.fit_bounds([[visibles["velib_lat"].min(), visibles["velib_lon"].min()],
                          [visibles["velib_lat"].max(), visibles["velib_lon"].max()]])
    demo = "<strong>MÉTÉO DE DÉMONSTRATION — mesures fictives</strong><br>" if frame["meteo_demonstration"].any() else ""
    legende = f"""<div style="position:fixed;bottom:20px;left:20px;z-index:9999;background:white;padding:12px;border:1px solid #888;max-width:380px">
    {demo}<b>Vélib’ + observations météo</b><br>{visibles.height} / {frame.height} stations affichées<br>
    Rayon maximal : {rayon_km:g} km — heures UTC<br>
    Rouge : zéro vélo dans ce snapshot.<br>Bleu : météo associée ; gris : météo indisponible.<br>
    Le passage à zéro est détecté séparément par <code>alert</code> sur deux snapshots.</div>"""
    carte.get_root().html.add_child(folium.Element(legende))
    chemin.parent.mkdir(parents=True, exist_ok=True)
    carte.save(str(chemin))
    return visibles.height


def generer(snapshot: Path, chemins_meteo: list[Path], sortie: Path, rayon_km=10.0, demonstration=False):
    frame = fusionner(lire_snapshot(snapshot), lire_meteo(chemins_meteo), rayon_km, demonstration)
    sortie.mkdir(parents=True, exist_ok=True)
    csv = sortie / "velib_meteo.csv"
    carte = sortie / "carte_velib_meteo.html"
    frame.write_csv(csv)
    nombre_affiche = creer_carte(frame, carte, rayon_km)
    return csv, carte, nombre_affiche, frame
