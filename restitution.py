"""Affichage Rich, journal standard et export du résultat."""
import logging
from pathlib import Path
from time import gmtime

from rich.console import Console
from rich.table import Table
from rich.text import Text

from collecte import ecrire_csv
from comparaison import Comparaison

LOGGER = logging.getLogger("velib")


def configurer_logs(dossier: Path) -> None:
    dossier.mkdir(parents=True, exist_ok=True)
    for handler in list(LOGGER.handlers):
        handler.close()
        LOGGER.removeHandler(handler)
    handler = logging.FileHandler(dossier / "alertes.log", encoding="utf-8")
    formatter = logging.Formatter("%(asctime)sZ %(levelname)s %(message)s", datefmt="%Y-%m-%dT%H:%M:%S")
    formatter.converter = gmtime
    handler.setFormatter(formatter)
    LOGGER.addHandler(handler)
    LOGGER.setLevel(logging.INFO)


def restituer(resultat: Comparaison, dossier: Path, console: Console, prefixe: str = "alertes") -> Path:
    chemin = ecrire_csv(resultat.alertes, dossier, prefixe)
    tableau = Table(title="Stations nouvellement vides", style="red")
    for titre in ("Identifiant", "Nom", "Avant", "Après", "Collecte ancienne", "Collecte récente"):
        tableau.add_column(titre, overflow="fold")
    for ligne in resultat.alertes.iter_rows(named=True):
        valeurs = [ligne[col] for col in ("stationcode", "name_apres", "numbikesavailable_avant", "numbikesavailable_apres", "collected_at_avant", "collected_at_apres")]
        tableau.add_row(*(Text(str(valeur), style="red") for valeur in valeurs))
        LOGGER.warning("Station %s (%s) passée à zéro : %s -> %s ; collectes %s -> %s ; dates source %s -> %s", *valeurs, ligne["duedate_avant"], ligne["duedate_apres"])
    if resultat.alertes.height:
        console.print(tableau)
    else:
        console.print("Aucune station n'est passée à zéro.")
    for ligne in resultat.non_comparables.iter_rows(named=True):
        message = f"Non comparable : {ligne['stationcode']} — {ligne['motif']}"
        console.print(Text(message, style="yellow"))
        LOGGER.info(message)
    console.print(f"Stations comparées : {resultat.nombre_comparees} | Alertes : {resultat.alertes.height} | Stations non comparables : {resultat.non_comparables.height}")
    console.print(Text(f"Export : {chemin}"))
    LOGGER.info("Comparaison terminée : %s comparées, %s alertes, %s non comparables ; export %s", resultat.nombre_comparees, resultat.alertes.height, resultat.non_comparables.height, chemin)
    return chemin
