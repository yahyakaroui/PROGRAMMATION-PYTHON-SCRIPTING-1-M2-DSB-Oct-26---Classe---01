"""Point d'entrée : snapshot, alert et demo."""
import argparse
from pathlib import Path

import polars as pl
import requests
from rich.console import Console
from rich.text import Text

from collecte import collecter, ecrire_csv
from comparaison import SnapshotInvalide, comparer, lire_snapshot
from restitution import LOGGER, configurer_logs, restituer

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
    args = parser.parse_args(argv)
    console = Console()
    try:
        configurer_logs(RACINE / "logs")
        LOGGER.info("Commande %s%s", args.commande, " (DONNÉES FICTIVES)" if args.commande == "demo" else "")
        if args.commande == "snapshot":
            chemin = collecter(RACINE / "data")
            LOGGER.info("Snapshot sauvegardé : %s", chemin)
            console.print(Text(f"Snapshot sauvegardé : {chemin}"))
        elif args.commande == "alert":
            restituer(comparer(lire_snapshot(args.ancien), lire_snapshot(args.recent)), RACINE / "outputs", console)
        else:
            demonstration(console)
        return 0
    except (requests.RequestException, OSError, UnicodeError, SnapshotInvalide, pl.exceptions.PolarsError) as exc:
        message = f"Échec : {exc}"
        LOGGER.error(message)
        console.print(Text(message, style="red"))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
