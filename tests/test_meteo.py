"""Tests métier hors réseau, données météo explicitement synthétiques."""
import os
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import polars as pl
import requests

from carte import fusionner, generer
from collecte import collecter
from comparaison import lire_snapshot
from meteo import MeteoInvalide, _lire_texte, lire_meteo, telecharger

ENTETE = "geo_id_insee;lat;lon;validity_time;t;u;ff;rr1\n"
FIXTURES = Path(__file__).parent / "fixtures" / "meteo_demo"


def bornes():
    return pl.DataFrame({
        "stationcode": ["001", "002", "003", "004", "005"],
        "name": ["Proche A", "Proche B", "Lointaine", "Sans coordonnées", "Autre heure"],
        "numbikesavailable": [2, 0, 3, 0, None],
        "collected_at": ["2026-12-02T19:04:13+01:00"] * 4 + ["2026-12-02T20:04:00+01:00"],
        "coordonnees_geo": ["48.82, 2.33", "48.95, 2.43", "49.5, 2.3", None, "48.82, 2.33"],
    })


class TestsMeteo(unittest.TestCase):
    def test_plus_proche_et_toutes_les_lignes(self):
        resultat = fusionner(bornes(), lire_meteo([FIXTURES]))
        self.assertEqual(resultat.height, 5)
        self.assertEqual(resultat["stationcode"].to_list(), bornes()["stationcode"].to_list())
        self.assertEqual(resultat["stationcode"].n_unique(), 5)
        self.assertEqual(resultat["meteo_station_id"].to_list(), ["75114001", "95088001", None, None, None])
        self.assertEqual(resultat["meteo_statut"].to_list(), ["ok", "ok", "hors_rayon", "coordonnees_invalides", "aucune_observation_horaire"])
        self.assertEqual(resultat["heure_cible_utc"][0], "2026-12-02T18:00:00+00:00")
        self.assertAlmostEqual(resultat["temperature_c"][0], 8.5)
        self.assertEqual(resultat["humidite_pct"][0], 93)
        self.assertAlmostEqual(resultat["vent_kmh"][0], 10.44)
        self.assertEqual(resultat["rr1_brut"][0], "-0.1")
        self.assertIsNone(resultat["precipitations_mm"][0])
        self.assertLess(resultat["distance_km"][0], 1)

    def test_egalite_departagee_par_identifiant(self):
        frame = _lire_texte(ENTETE + "00000002;48.82;2.33;2026-12-02T18:00:00Z;280;90;1;0\n"
                            + "00000001;48.82;2.33;2026-12-02T18:00:00Z;281;80;2;0\n", "fictif")
        for meteo in (frame, frame.reverse()):
            resultat = fusionner(bornes(), meteo)
            self.assertEqual(resultat["meteo_station_id"][0], "00000001")
            self.assertEqual(resultat["distance_km"][0], 0)

    def test_un_seul_poste_et_rayon_configurable(self):
        meteo = lire_meteo([FIXTURES / "DEMONSTRATION_montsouris_20261202T180000Z.csv"])
        resultat = fusionner(bornes(), meteo, 1)
        self.assertEqual(resultat["meteo_station_id"].to_list(), ["75114001", None, None, None, None])
        for rayon in (0, -1, float("nan"), float("inf")):
            with self.subTest(rayon=rayon), self.assertRaises(MeteoInvalide):
                fusionner(bornes(), meteo, rayon)

    def test_aucun_csv_et_coordonnees_invalides(self):
        with TemporaryDirectory() as tmp:
            meteo = lire_meteo([Path(tmp)])
            resultat = fusionner(bornes(), meteo)
            self.assertEqual(resultat.height, 5)
            self.assertEqual(resultat["meteo_station_id"].null_count(), 5)
            for valeur in ("91, 2", "48, 181", "nan, 2", "inf, 2", "48, 2, 3", "abc", ""):
                frame = bornes().with_columns(pl.lit(valeur).alias("coordonnees_geo"))
                self.assertEqual(fusionner(frame, meteo)["velib_lat"].null_count(), 5)
            self.assertEqual(fusionner(bornes().drop("coordonnees_geo"), meteo)["velib_lat"].null_count(), 5)

    def test_carte_conserve_bornes_sans_meteo(self):
        with TemporaryDirectory() as tmp:
            dossier = Path(tmp)
            snapshot = dossier / "snapshot.csv"
            bornes().write_csv(snapshot)
            csv, carte, compte, frame = generer(snapshot, [FIXTURES], dossier / "sortie", demonstration=True)
            self.assertEqual(compte, 4)
            self.assertEqual(pl.read_csv(csv, infer_schema=False).height, 5)
            contenu = carte.read_text(encoding="utf-8")
            self.assertEqual(contenu.count("L.marker("), 4)
            for attendu in ("Météo indisponible", "Lointaine", "Autre heure", "MarkerCluster", "zéro vélo dans ce snapshot", "MÉTÉO DE DÉMONSTRATION", "8,5 °C", "10,4 km/h"):
                self.assertIn(attendu, contenu)
            self.assertNotIn("-0,1 mm", contenu)
            self.assertTrue(frame["meteo_demonstration"].all())

    def test_validation_exports_et_doublons(self):
        with TemporaryDirectory() as tmp:
            dossier = Path(tmp)
            a = dossier / "Postman.csv"
            texte = ENTETE + "00123456;48.82;2.33;2026-12-02T19:00:00+01:00;281.65;93;2.9;-0.1\n"
            a.write_text("\ufeff" + texte, encoding="utf-8")
            (dossier / "copie.csv").write_text(texte, encoding="utf-8")
            frame = lire_meteo([dossier])
            self.assertEqual(frame.height, 1)
            self.assertEqual(frame["geo_id_insee"][0], "00123456")
            self.assertEqual(frame["validity_time"][0], "2026-12-02T18:00:00+00:00")
            (dossier / "copie.csv").write_text(texte.replace("281.65", "285"), encoding="utf-8")
            with self.assertRaisesRegex(MeteoInvalide, "contradictoires"):
                lire_meteo([dossier])
            for texte_invalide in ("id,t\n1,2", ENTETE + "001;48\n", texte.replace("19:00:00+01:00", "19:00:00")):
                with self.subTest(texte=texte_invalide), self.assertRaises(MeteoInvalide):
                    _lire_texte(texte_invalide, "fictif")

    def test_mesures_manquantes(self):
        frame = _lire_texte("geo_id_insee;lat;lon;validity_time\n00123456;48.82;2.33;2026-12-02T18:00:00Z\n", "fictif")
        resultat = fusionner(bornes(), frame)
        self.assertEqual(resultat["meteo_statut"][0], "ok")
        self.assertIsNone(resultat["temperature_c"][0])
        self.assertIsNone(resultat["precipitations_mm"][0])

    @patch.dict(os.environ, {"METEOFRANCE_API_KEY": "secret-de-test"})
    @patch("meteo.requests.get")
    def test_telechargement_heure_parametres_et_pas_ecrasement(self, get):
        maintenant = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        instant = maintenant.isoformat().replace("+00:00", "Z")
        get.return_value.status_code = 200
        get.return_value.content = (ENTETE + f"75114001;48.82;2.33;{instant};281.65;93;2.9;-0.1\n").encode()
        with TemporaryDirectory() as tmp:
            dossier = Path(tmp)
            for _ in range(2):
                chemins = telecharger([maintenant.replace(minute=4).isoformat()], dossier, ["75114001"])
                self.assertEqual(len(chemins), 1)
            self.assertEqual(len(list(dossier.glob("*.csv"))), 2)
            self.assertNotIn("secret-de-test", chemins[0].read_text())
        self.assertEqual(get.call_args.kwargs["params"], {"id_station": "75114001", "date": instant, "format": "csv"})
        self.assertEqual(get.call_args.kwargs["headers"], {"apikey": "secret-de-test"})
        self.assertFalse(get.call_args.kwargs["allow_redirects"])

    @patch.dict(os.environ, {"METEOFRANCE_API_KEY": "secret-de-test"})
    @patch("meteo.requests.get")
    def test_erreurs_api_sans_secret_et_mauvaise_heure(self, get):
        maintenant = datetime.now(timezone.utc).isoformat()
        with TemporaryDirectory() as tmp:
            get.side_effect = requests.Timeout("secret-de-test")
            with self.assertRaises(MeteoInvalide) as contexte:
                telecharger([maintenant], Path(tmp))
            self.assertNotIn("secret-de-test", str(contexte.exception))
            get.side_effect = None
            get.return_value.status_code = 401
            with self.assertRaisesRegex(MeteoInvalide, "HTTP 401"):
                telecharger([maintenant], Path(tmp))
            get.return_value.status_code = 200
            get.return_value.content = (ENTETE + "75114001;48;2;2000-01-01T00:00:00Z;280;90;2;0\n").encode()
            with self.assertRaisesRegex(MeteoInvalide, "autre heure"):
                telecharger([maintenant], Path(tmp))
            self.assertEqual(list(Path(tmp).glob("*.csv")), [])

    @patch("meteo.requests.get")
    def test_trop_ancien_ou_absence_de_cle(self, get):
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(MeteoInvalide, "trop ancien"):
                telecharger(["2000-01-01T18:04:00Z"], Path(tmp))
            with patch.dict(os.environ, {}, clear=True), self.assertRaisesRegex(MeteoInvalide, "absente"):
                telecharger([datetime.now(timezone.utc).isoformat()], Path(tmp))
        get.assert_not_called()

    @patch("collecte.requests.get")
    def test_collecte_station_sans_nom_conservee(self, get):
        get.return_value.content = b"stationcode;name;numbikesavailable\n001;;3\n"
        with TemporaryDirectory() as tmp:
            frame = lire_snapshot(collecter(Path(tmp)))
        self.assertEqual(frame["stationcode"].to_list(), ["001"])
        self.assertIn("nom non renseigné", frame["name"][0])


if __name__ == "__main__":
    unittest.main()
