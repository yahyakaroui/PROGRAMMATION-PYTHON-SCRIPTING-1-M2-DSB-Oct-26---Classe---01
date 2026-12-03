"""Statistiques descriptives d'un seul CSV enrichi, y compris sans coordonnées."""
import math


def nombre_fini(valeur):
    if valeur is None or isinstance(valeur, bool):
        return None
    try:
        valeur = float(valeur)
    except (ValueError, TypeError, OverflowError):
        return None
    return valeur if math.isfinite(valeur) else None


def calculer_statistiques(lignes):
    groupes_pluie = [
        {"label": "Pluie mesurée", "station_count": 0, "empty_count": 0},
        {"label": "Pas de pluie mesurée", "station_count": 0, "empty_count": 0},
    ]
    bornes = [5, 10, 15, 20]
    temperatures = [
        {"label": label, "station_count": 0, "_total": 0}
        for label in ("< 5 °C", "5 à < 10 °C", "10 à < 15 °C", "15 à < 20 °C", "≥ 20 °C")
    ]
    total = connues = vides = velos = associees = 0
    capacites, temperatures_points = [], []
    for ligne in lignes:
        total += 1
        associee = ligne.get("meteo_statut") == "ok"
        associees += int(associee)
        disponibilite = nombre_fini(ligne.get("numbikesavailable"))
        if disponibilite is None or disponibilite < 0 or not disponibilite.is_integer():
            continue
        disponibilite = int(disponibilite)
        connues += 1
        velos += disponibilite
        vides += int(disponibilite == 0)
        capacite = nombre_fini(ligne.get("capacity"))
        point = None
        if capacite is not None and capacite >= 0 and capacite.is_integer():
            point = {"stationcode": str(ligne.get("stationcode") or ""),
                     "name": str(ligne.get("name") or ligne.get("stationcode") or ""),
                     "capacity": int(capacite), "numbikesavailable": disponibilite}
            capacites.append(point)
        if not associee:
            continue
        pluie = nombre_fini(ligne.get("precipitations_mm"))
        if pluie is not None and pluie >= 0:
            groupe = groupes_pluie[0 if pluie > 0 else 1]
            groupe["station_count"] += 1
            groupe["empty_count"] += int(disponibilite == 0)
        temperature = nombre_fini(ligne.get("temperature_c"))
        demonstration = str(ligne.get("meteo_demonstration", False)).strip().lower() in ("true", "1")
        poste = ligne.get("meteo_station_id")
        if point is not None and capacite > 0 and temperature is not None and not demonstration and poste is not None and str(poste).strip():
            temperatures_points.append({**point, "temperature_c": temperature,
                                        "fill_rate_pct": disponibilite / capacite * 100,
                                        "meteo_station_id": str(poste),
                                        "meteo_station_nom": str(ligne.get("meteo_station_nom") or poste)})
        if temperature is not None:
            groupe = temperatures[sum(temperature >= borne for borne in bornes)]
            groupe["station_count"] += 1
            groupe["_total"] += disponibilite
    for groupe in groupes_pluie:
        groupe["empty_share_pct"] = 100 * groupe["empty_count"] / groupe["station_count"] if groupe["station_count"] else None
    for groupe in temperatures:
        somme = groupe.pop("_total")
        groupe["mean_bikes"] = somme / groupe["station_count"] if groupe["station_count"] else None
    return {
        "station_count": total, "known_availability_count": connues,
        "unknown_availability_count": total - connues, "available_bikes": velos if connues else None,
        "empty_count": vides, "empty_share_pct": 100 * vides / connues if connues else None,
        "weather_matched_count": associees, "rain_groups": groupes_pluie,
        "temperature_bins": temperatures,
        "capacity_points": capacites, "temperature_points": temperatures_points,
        "temperature_weather_station_count": len({p["meteo_station_id"] for p in temperatures_points}),
    }
