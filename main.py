"""Point d'entrée : snapshot, alert, demo, meteo et carte."""
import argparse
from pathlib import Path

import polars as pl
import requests
from rich.console import Console
from rich.text import Text

from collecte import collecter, ecrire_csv
from comparaison import SnapshotInvalide, comparer, lire_snapshot
from restitution import LOGGER, configurer_logs, restituer
from meteo import MeteoInvalide, heure, heures_snapshot, telecharger

RACINE = Path(__file__).resolve().parent


def demonstration(console: Console) -> None:
    console.print("DÉMONSTRATION — données entièrement fictives, sans réseau.")
    commun = {"stationcode": ["001", "002", "003", "004", "005", "006"],
              "name": ["Fictive A", "Fictive B", "Fictive C", "Fictive D", "Fictive E", "Fictive F"]}
    ancien = pl.DataFrame({**commun, "numbikesavailable": ["3", "0", "4", "0", "2", "1"],
                          "collected_at": ["2026-01-01T12:00:00+00:00"] * 6})
    recent = pl.DataFrame({**commun, "numbikesavailable": ["0", "0", "2", "5", None, "1"],
                          "collected_at": ["2026-01-01T12:05:00+00:00"] * 6}).filter(pl.col("stationcode") != "006").reverse()
    # Dossier distinct de data/ : aucun vrai relevé n'est modifié.
    dossier = RACINE / "outputs" / "demo"
    avant = ecrire_csv(ancien, dossier, "fictif_ancien")
    apres = ecrire_csv(recent, dossier, "fictif_recent")
    restituer(comparer(lire_snapshot(avant), lire_snapshot(apres)), dossier, console, "alertes_fictives")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Vélib' : détecter les stations passées à zéro vélo.")
    commandes = parser.add_subparsers(dest="commande", required=True)
    commandes.add_parser("snapshot", help="Collecter toutes les stations")
    alert = commandes.add_parser("alert", help="Comparer ancien puis récent")
    alert.add_argument("ancien", type=Path)
    alert.add_argument("recent", type=Path)
    commandes.add_parser("demo", help="Données fictives, sans réseau")
    meteo = commandes.add_parser("meteo", help="Télécharger les observations horaires Météo-France")
    source = meteo.add_mutually_exclusive_group(required=True)
    source.add_argument("--snapshot", type=Path, help="Utiliser collected_at d'un snapshot")
    source.add_argument("--date", help="Date ISO 8601 avec fuseau, arrondie au début de l'heure UTC")
    meteo.add_argument("--postes", nargs="+", help="Identifiants des postes (par défaut Montsouris, Le Bourget, Orly)")
    meteo.add_argument("--sortie", type=Path, default=RACINE / "data" / "meteo")
    carte = commandes.add_parser("carte", help="Fusionner un snapshot et les CSV météo, puis créer une carte")
    carte.add_argument("snapshot", type=Path)
    carte.add_argument("--meteo", type=Path, nargs="+", default=[RACINE / "data" / "meteo"], help="Dossier(s) ou CSV météo Postman")
    carte.add_argument("--rayon-km", type=float, default=10.0)
    carte.add_argument("--sortie", type=Path, default=RACINE / "outputs")
    carte.add_argument("--donnees-demo", action="store_true", help="Signaler explicitement une météo fictive dans le CSV et la carte")
    enrichir = commandes.add_parser("enrichir", help="Même traitement national que l’API mobile ; sans argument, créer un snapshot")
    enrichir.add_argument("snapshot", nargs="?", type=Path)
    enrichir.add_argument("--meteo-national", type=Path, help="CSV national réel déjà téléchargé (sans clé)")
    enrichir.add_argument("--rayon-km", type=float, default=10.0)
    args = parser.parse_args(argv)
    console = Console()
    try:
        configurer_logs(RACINE / "logs")
        LOGGER.info("Commande %s%s", args.commande, " (DONNÉES FICTIVES)" if args.commande == "demo" or getattr(args, "donnees_demo", False) else "")
        if args.commande == "snapshot":
            chemin = collecter(RACINE / "data")
            LOGGER.info("Snapshot sauvegardé : %s", chemin)
            console.print(Text(f"Snapshot sauvegardé : {chemin}"))
            frame = lire_snapshot(chemin)
            console.print(Text(f"Collecte réelle : {frame['collected_at'][0]} ; {frame.height} stations"))
            if "coordonnees_geo" not in frame.columns or frame["coordonnees_geo"].null_count() == frame.height:
                console.print(Text("Paris Data n'a fourni aucune coordonnée : stations conservées dans le CSV ; utilisez un snapshot avec coordonnées pour afficher des points.", style="yellow"))
        elif args.commande == "alert":
            restituer(comparer(lire_snapshot(args.ancien), lire_snapshot(args.recent)), RACINE / "outputs", console)
        elif args.commande == "meteo":
            heures = heures_snapshot(lire_snapshot(args.snapshot)) if args.snapshot else [heure(args.date)]
            for instant in heures:
                console.print(Text(f"Heure météo demandée (UTC) : {instant}"))
            for chemin in telecharger(heures, args.sortie, args.postes):
                console.print(Text(f"Météo sauvegardée : {chemin}"))
        elif args.commande == "carte":
            from carte import generer
            csv, carte_html, nombre, frame = generer(args.snapshot, args.meteo, args.sortie, args.rayon_km, args.donnees_demo)
            console.print(Text(f"CSV : {csv}\nCarte : {carte_html}\nStations affichées : {nombre} / {frame.height} ; météo associée : {frame.filter(pl.col('meteo_statut') == 'ok').height}"))
            for statut, compte in frame.group_by("meteo_statut").len().iter_rows():
                console.print(Text(f"  {statut} : {compte}"))
        elif args.commande == "enrichir":
            from services import ServiceSnapshots
            resultat = ServiceSnapshots(RACINE).traiter(args.snapshot, args.rayon_km, args.meteo_national)
            console.print(Text(f"Snapshot : {resultat['id']}\nÉtat : {resultat['state']}\n{resultat['message']}\nPostes météo : {resultat['weather_count']} ; bornes associées : {resultat['matched_count']} / {resultat['velib_count']}"))
            return 0 if resultat["state"] == "termine" else 2
        else:
            demonstration(console)
        return 0
    except (requests.RequestException, OSError, UnicodeError, SnapshotInvalide, MeteoInvalide, pl.exceptions.PolarsError) as exc:
        message = f"Échec : {exc}"
        LOGGER.error(message)
        console.print(Text(message, style="red"))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
