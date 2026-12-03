"""Serveur de test isolé : 403, réessai réussi, puis nouveau relevé.

Utilisé uniquement par frontend/scripts/check-dashboard.cjs. Toutes les données
sont fictives et écrites dans un répertoire temporaire, jamais dans data/.
"""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import polars as pl
import uvicorn

from backend.app import creer_application
from meteo import _lire_texte
from meteo_national import NationalIndisponible


def main():
    with TemporaryDirectory(prefix="velib_dashboard_TEST_") as tmp:
        root = Path(tmp)
        (root / 'data').mkdir()
        weather_file = root / 'meteo_TEST.csv'
        csv = ('geo_id_insee;lat;lon;validity_time;t;u;ff;rr1\n'
               'TEST1;48.8222;2.3378;2026-12-02T18:00:00Z;281.65;90;2;1\n'
               'TEST2;48.95;2.5;2026-12-02T18:00:00Z;291.15;70;1;0\n')
        weather_file.write_text(csv, encoding='utf-8')
        weather = _lire_texte(csv, 'DONNEES DE TEST')
        count = 0

        def collect(_):
            nonlocal count
            count += 1
            path = root / 'data' / f'snapshot_TEST_{count}.csv'
            pl.DataFrame({
                'stationcode': [f'{i:03}' for i in range(7)],
                'name': [f'Station TEST {i}' for i in range(7)],
                'numbikesavailable': [0, 4, None, 2, 0, 6, 3] if count == 1 else [1, 8, None, 0, 0, 2, 5],
                'capacity': [10, 20, 30, 0, None, 20, 15],
                'collected_at': [f'2026-12-02T18:{count:02}:00Z'] * 7,
                'coordonnees_geo': ['48.8222,2.3378'] * 3 + ['48.95,2.5'] * 3 + [None],
            }).write_csv(path)
            return path

        with patch.dict('os.environ', {'METEOFRANCE_CSV_DIR': str(root / 'national')}), \
             patch('services.collecter', side_effect=collect), \
             patch('services.obtenir_national', side_effect=[
                 NationalIndisponible('Paquet Observations HTTP 403 (code 900908). Abonnement requis.', 'autorisation', 403, '900908'),
                 (weather, weather_file), (weather, weather_file),
             ]):
            uvicorn.run(creer_application(root), host='127.0.0.1', port=8001)


if __name__ == '__main__':
    main()
