"""Paquet DPPaquetObs, repli local DPObs réel et contrôle de validity_time.

Swagger : API 225b5f88-0df0-4b20-9261-74ded7beac54, /paquet/stations/horaire.
Le dossier national est réservé aux CSV RÉELS, jamais aux fixtures de démonstration.
"""
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import polars as pl
import requests

from meteo import POSTES, MeteoInvalide, _lire_texte, heure, lire_meteo, nombre, telecharger, utc

URL_NATIONAL = "https://public-api.meteofrance.fr/public/DPPaquetObs/v2/paquet/stations/horaire"


def _cle_et_source() -> tuple[str | None, str]:
    """Priorité à l'environnement, puis au fichier Python local du backend."""
    def nettoyer(valeur):
        if not isinstance(valeur, str):
            return None
        valeur = valeur.strip()
        return valeur if valeur and valeur != "COLLE_" + "TA_NOUVELLE_CLE_ICI" else None

    cle = nettoyer(os.environ.get("METEOFRANCE_API_KEY"))
    if cle:
        return cle, "environnement METEOFRANCE_API_KEY"
    try:
        from meteo_secret import METEOFRANCE_API_KEY
    except (ImportError, OSError):
        return None, "aucune"
    except SyntaxError:
        # Le texte d'une erreur de syntaxe peut contenir la clé : ne pas le propager.
        raise NationalIndisponible("Fichier meteo_secret.py invalide. Vérifiez l’affectation de la clé entre guillemets, puis redémarrez FastAPI.", "configuration") from None
    cle = nettoyer(METEOFRANCE_API_KEY)
    return cle, "meteo_secret.py" if cle else "aucune"


def lire_cle() -> str | None:
    return _cle_et_source()[0]


def source_cle() -> str:
    """Diagnostic autorisé : uniquement le nom de la source, jamais sa valeur."""
    return _cle_et_source()[1]


def code_passerelle(reponse) -> str | None:
    """Ne jamais propager les textes ni les en-têtes d'une réponse d'authentification."""
    try:
        code = reponse.json().get("code")
        if isinstance(code, (str, int)) and len(str(code)) == 6 and str(code).isascii() and str(code).isdigit():
            return str(code)
    except (ValueError, AttributeError, TypeError):
        pass
    return None


class NationalIndisponible(MeteoInvalide):
    def __init__(self, message, code="indisponible", http_status=None, gateway_code=None):
        super().__init__(message)
        self.code = code
        self.http_status = http_status
        self.gateway_code = gateway_code


def observations_heure(frame: pl.DataFrame, cible: str) -> pl.DataFrame:
    return frame.filter(pl.col("validity_time") == heure(cible))


def obtenir_postes(cible: str, dossier: Path):
    """Repli réel DPObs autorisé, limité aux trois postes historiques du projet."""
    cible = heure(cible)
    for chemin in sorted(dossier.glob('dpobs_postes_*.csv'), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            frame = observations_heure(lire_meteo([chemin]), cible)
            if not frame.is_empty():
                return frame, chemin
        except (MeteoInvalide, OSError, UnicodeError):
            continue
    cle = lire_cle()
    fichiers = []
    for poste in POSTES:
        try:
            fichiers.extend(telecharger([cible], dossier / 'postes', [poste], cle=cle))
        except MeteoInvalide:
            # Un poste indisponible n'efface pas les observations valides des autres.
            continue
    if not fichiers:
        try:
            (dossier / 'postes').rmdir()  # Seulement un dossier vide créé par les essais.
        except OSError:
            pass
        raise NationalIndisponible('Aucune observation réelle disponible sur les postes de repli.', 'postes_indisponibles')
    frame = observations_heure(lire_meteo(fichiers), cible)
    if frame.is_empty():
        raise NationalIndisponible('Les observations des postes ne correspondent pas à l’heure du relevé.', 'autre_heure')
    chemin = dossier / f'dpobs_postes_{utc(cible):%Y%m%dT%H%M%SZ}_{uuid4().hex[:8]}.csv'
    frame.drop('meteo_source').write_csv(chemin, separator=';')
    return observations_heure(lire_meteo([chemin]), cible), chemin


def obtenir_national(cible: str, dossier: Path, fichier: Path | None = None):
    cible = heure(cible)
    dossier.mkdir(parents=True, exist_ok=True)
    if fichier is not None:
        frame = observations_heure(lire_meteo([fichier]), cible)
        if frame.is_empty():
            raise NationalIndisponible("Le CSV national ne contient aucune observation à l’heure UTC demandée.", "autre_heure")
        return frame, fichier
    # Un seul paquet par heure est choisi. Ne pas concaténer différentes révisions.
    candidats = sorted(dossier.glob("*.csv"), key=lambda p: p.stat().st_mtime, reverse=True)
    # Préférer un paquet complet en cache ; le repli réel reste lisible hors ligne.
    for chemin in sorted(candidats, key=lambda p: p.name.startswith('dpobs_postes_')):
        if "DEMONSTRATION" in chemin.name.upper():
            continue
        try:
            frame = observations_heure(lire_meteo([chemin]), cible)
        except (MeteoInvalide, OSError, UnicodeError):
            continue
        if not frame.is_empty():
            return frame, chemin
    if utc(cible) < datetime.now(timezone.utc) - timedelta(hours=24):
        raise NationalIndisponible("Heure trop ancienne pour l’API (24 h). Déposez un CSV national réel correspondant dans data/meteo/national, puis réessayez l’enrichissement de ce relevé.", "trop_ancien")
    cle = lire_cle()
    if not cle:
        raise NationalIndisponible("Clé Météo-France absente. Renseignez METEOFRANCE_API_KEY dans meteo_secret.py côté Python (ou dans l’environnement), puis redémarrez FastAPI ; ou déposez un CSV national réel dans data/meteo/national.", "cle_absente")
    try:
        reponse = requests.get(URL_NATIONAL, params={"date": cible.replace("+00:00", "Z"), "format": "csv"},
                               headers={"apikey": cle}, timeout=(10, 60), allow_redirects=False)
    except requests.RequestException:
        raise NationalIndisponible("Service Paquet Observations inaccessible. Réessayez l’enrichissement du même relevé.", "reseau") from None
    if reponse.status_code in (401, 403):
        gateway_code = code_passerelle(reponse)
        if reponse.status_code == 403 and gateway_code == '900908':
            try:
                return obtenir_postes(cible, dossier)
            except MeteoInvalide:
                pass  # Conserver le diagnostic original si le repli n'a pas de données.
        precision = f" (code {gateway_code})" if gateway_code else ""
        if gateway_code == "900908":
            conseil = "Cette clé n’a pas accès à Paquet Observations v2. Souscrivez à cette API pour la même application, vérifiez l’abonnement actif, puis générez une nouvelle clé API de production après la souscription. L’autorisation DPObs/v2 seule ne couvre pas DPPaquetObs/v2."
        else:
            conseil = "Vérifiez la validité de la clé API de production et l’abonnement actif de la même application à Paquet Observations v2. L’autorisation DPObs/v2 seule ne suffit pas."
        raise NationalIndisponible(f"Paquet Observations HTTP {reponse.status_code}{precision}. {conseil} Placez la nouvelle clé uniquement dans meteo_secret.py ; si une ancienne variable METEOFRANCE_API_KEY est définie, supprimez-la dans le terminal de lancement. Redémarrez FastAPI, puis réessayez la météo du même relevé.", "autorisation", reponse.status_code, gateway_code)
    if reponse.status_code in (204, 404):
        raise NationalIndisponible(f"Paquet national pas encore disponible pour {cible} (HTTP {reponse.status_code}). Réessayez l’enrichissement du même relevé après publication.", "non_publiee", reponse.status_code)
    if reponse.status_code != 200:
        raise NationalIndisponible(f"Paquet Observations HTTP {reponse.status_code}. Réessayez plus tard, sans recréer le relevé Vélib’.", "http", reponse.status_code)
    try:
        texte = reponse.content.decode("utf-8-sig")
        brut = _lire_texte(texte, "Paquet national")
        frame = observations_heure(brut, cible)
    except (MeteoInvalide, UnicodeError, pl.exceptions.PolarsError):
        raise NationalIndisponible("Réponse Paquet Observations inexploitable ; aucun fichier enregistré.", "format") from None
    if frame.is_empty():
        raise NationalIndisponible("Aucune validity_time ne correspond à l’heure demandée. Réessayez après publication ; aucune autre heure ne sera utilisée.", "autre_heure")
    chemin = dossier / f"national_{utc(cible):%Y%m%dT%H%M%SZ}_{uuid4().hex[:8]}.csv"
    # Ne conserver que les colonnes météo connues : aucune donnée d'authentification.
    brut.drop("meteo_source").write_csv(chemin, separator=";")
    return observations_heure(lire_meteo([chemin]), cible), chemin


def couche_meteo(frame: pl.DataFrame) -> list[dict]:
    resultat = []
    for r in frame.iter_rows(named=True):
        lat, lon = nombre(r["lat"]), nombre(r["lon"])
        if lat is None or lon is None or not -90 <= lat <= 90 or not -180 <= lon <= 180:
            continue
        t, u, ff, rr = (nombre(r[c]) for c in ("t", "u", "ff", "rr1"))
        resultat.append({"id": r["geo_id_insee"], "lat": lat, "lon": lon, "observed_at": r["validity_time"],
                         "temperature_c": round(t - 273.15, 2) if t is not None else None,
                         "humidite_pct": u, "vent_kmh": round(ff * 3.6, 2) if ff is not None else None,
                         "precipitations_mm": rr if rr is not None and rr >= 0 else None})
    return resultat
