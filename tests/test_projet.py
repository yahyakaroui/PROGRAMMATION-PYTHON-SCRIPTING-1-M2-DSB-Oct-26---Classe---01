"""Tests hors réseau : unittest ne nécessite aucune dépendance supplémentaire."""
import io
import logging
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import polars as pl
import requests
from rich.console import Console

from collecte import collecter, ecrire_csv
from comparaison import SnapshotInvalide, comparer, lire_snapshot
from main import main
from restitution import LOGGER, configurer_logs, restituer


def relevé(ids, nombres):
    return pl.DataFrame({"stationcode": ids, "name": [f"Station {i}" for i in ids],
                         "numbikesavailable": nombres,
                         "collected_at": ["2026-01-01T12:00:00+00:00"] * len(ids)},
                        schema_overrides={"numbikesavailable": pl.String})


class TestsProjet(unittest.TestCase):
    def test_transitions_et_ordre(self):
        ancien = relevé(["001", "002", "003", "004"], ["3", "0", "4", "0"])
        recent = relevé(["004", "002", "001", "003"], ["2", "0", "0", "5"])
        resultat = comparer(ancien, recent)
        self.assertEqual(resultat.alertes["stationcode"].to_list(), ["001"])
        self.assertEqual(resultat.nombre_comparees, 4)

    def test_absences_et_null(self):
        resultat = comparer(relevé(["01", "02", "03"], ["2", "2", None]),
                             relevé(["02", "03", "04"], [None, "0", "0"]))
        self.assertEqual(resultat.alertes.height, 0)
        self.assertEqual(resultat.non_comparables.height, 4)
        self.assertEqual(resultat.nombre_comparees, 0)

    def test_fichiers_invalides(self):
        valide = relevé(["01"], ["2"])
        invalides = [relevé(["01"], ["-1"]), relevé(["01"], ["1.5"]),
                     relevé(["01"], ["abc"]), relevé(["01", "01"], ["2", "3"]),
                     relevé([""], ["0"]), valide.drop("name"),
                     valide.with_columns(pl.lit("2026-01-01T12:00:00").alias("collected_at"))]
        with TemporaryDirectory() as tmp:
            for index, frame in enumerate(invalides):
                with self.subTest(index=index):
                    chemin = ecrire_csv(frame, Path(tmp), "invalide")
                    with self.assertRaises(SnapshotInvalide):
                        lire_snapshot(chemin)

    def test_identifiant_texte_et_sauvegardes_distinctes(self):
        with TemporaryDirectory() as tmp:
            frame = relevé(["0001"], ["0"])
            a = ecrire_csv(frame, Path(tmp), "test")
            b = ecrire_csv(frame, Path(tmp), "test")
            self.assertNotEqual(a, b)
            self.assertEqual(lire_snapshot(a)["stationcode"][0], "0001")

    def test_export_vide_et_message(self):
        resultat = comparer(relevé(["01"], ["0"]), relevé(["01"], ["0"]))
        with TemporaryDirectory() as tmp:
            sortie = io.StringIO()
            chemin = restituer(resultat, Path(tmp), Console(file=sortie))
            frame = pl.read_csv(chemin)
            self.assertEqual(frame.height, 0)
            self.assertIn("stationcode", frame.columns)
            self.assertIn("Aucune station", sortie.getvalue())

    def test_warning_et_logs_sans_couleur(self):
        resultat = comparer(relevé(["01"], ["2"]), relevé(["01"], ["0"]))
        with TemporaryDirectory() as tmp:
            configurer_logs(Path(tmp))
            with self.assertLogs("velib", level=logging.WARNING) as journal:
                restituer(resultat, Path(tmp), Console(file=io.StringIO(), force_terminal=True))
            self.assertEqual(len(journal.records), 1)
            self.assertEqual(journal.records[0].levelno, logging.WARNING)
            restituer(resultat, Path(tmp), Console(file=io.StringIO()))
            for handler in LOGGER.handlers:
                handler.flush()
                handler.close()
            texte = (Path(tmp) / "alertes.log").read_text(encoding="utf-8")
            self.assertIn("WARNING", texte)
            self.assertNotIn("\x1b[", texte)
            LOGGER.handlers.clear()

    @patch("collecte.requests.get")
    def test_collecte_complete_et_dates(self, get):
        get.return_value.content = b"stationcode;name;numbikesavailable;duedate;ebike\n001;Test;3;2026-01-01T10:00:00+00:00;1\n"
        with TemporaryDirectory() as tmp:
            frame = lire_snapshot(collecter(Path(tmp)))
            self.assertEqual(frame["stationcode"][0], "001")
            self.assertIn("duedate", frame.columns)
            self.assertIn("ebike", frame.columns)
            self.assertTrue(frame["collected_at"][0].endswith("+00:00"))
        self.assertEqual(get.call_args.kwargs["params"]["limit"], -1)
        self.assertIn("timeout", get.call_args.kwargs)
        get.return_value.raise_for_status.assert_called_once()

    @patch("main.configurer_logs")
    @patch("main.collecter", side_effect=requests.Timeout("Délai dépassé"))
    def test_erreur_reseau_code_sortie(self, collecter_mock, logs_mock):
        with patch("main.Console"):
            self.assertEqual(main(["snapshot"]), 1)

    def test_csv_tronque_ou_entetes_dupliques(self):
        with TemporaryDirectory() as tmp:
            chemin = Path(tmp) / "malforme.csv"
            for contenu in ("a,a\n1,2\n", "stationcode,name,numbikesavailable,collected_at\n01,Test\n"):
                chemin.write_text(contenu, encoding="utf-8")
                with self.assertRaises(SnapshotInvalide):
                    lire_snapshot(chemin)


if __name__ == "__main__":
    unittest.main()
