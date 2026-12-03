"""API et paquet national : tests simulés, distincts des vérifications réseau réelles."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import time
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
import polars as pl
import requests

from backend.app import creer_application
from collecte import collecter
from meteo import _lire_texte
from meteo_national import NationalIndisponible, URL_NATIONAL, obtenir_national, obtenir_postes
from services import ServiceSnapshots

ENTETE = 'geo_id_insee;lat;lon;validity_time;t;u;ff;rr1\n'
HEURE = '2026-12-02T18:00:00Z'
CSV = ENTETE + f'75114001;48.8222;2.3378;{HEURE};281.65;93;2.9;-0.1\n'


class TestsNational(unittest.TestCase):
    @patch('meteo_national.requests.get')
    def test_cache_reel_sans_cle_et_controle_heure(self, get):
        with TemporaryDirectory() as tmp, patch.dict(os.environ, {}, clear=True):
            dossier = Path(tmp)
            (dossier / 'export_postman.csv').write_text(CSV, encoding='utf-8')
            frame, fichier = obtenir_national(HEURE, dossier)
            self.assertEqual(frame.height, 1)
            self.assertEqual(fichier.name, 'export_postman.csv')
            with self.assertRaisesRegex(NationalIndisponible, 'aucune observation'):
                obtenir_national('2026-12-02T19:00:00Z', dossier, fichier)
        get.assert_not_called()

    @patch.dict(os.environ, {'METEOFRANCE_API_KEY': 'cle-test-fictive'})
    @patch('meteo_national.requests.get')
    def test_requete_nationale_officielle_et_cache(self, get):
        maintenant = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0).isoformat()
        get.return_value.status_code = 200
        get.return_value.content = CSV.replace(HEURE, maintenant).encode()
        with TemporaryDirectory() as tmp:
            frame, fichier = obtenir_national(maintenant, Path(tmp))
            self.assertEqual(frame.height, 1)
            self.assertNotIn('cle-test-fictive', fichier.read_text())
            obtenir_national(maintenant, Path(tmp))
            self.assertEqual(get.call_count, 1)
        self.assertEqual(get.call_args.args[0], URL_NATIONAL)
        self.assertEqual(get.call_args.kwargs['params'], {'date': maintenant.replace('+00:00', 'Z'), 'format': 'csv'})
        self.assertEqual(get.call_args.kwargs['headers'], {'apikey': 'cle-test-fictive'})

    @patch.dict(os.environ, {'METEOFRANCE_API_KEY': 'cle-test-fictive'})
    @patch('meteo_national.requests.get')
    def test_autorisation_publication_reseau_et_heure_incorrecte(self, get):
        maintenant = datetime.now(timezone.utc).isoformat()
        with TemporaryDirectory() as tmp:
            for statut, code in [(401, 'autorisation'), (403, 'autorisation'), (404, 'non_publiee'), (204, 'non_publiee'), (429, 'http')]:
                get.return_value.status_code = statut
                with self.subTest(statut=statut), self.assertRaises(NationalIndisponible) as erreur:
                    obtenir_national(maintenant, Path(tmp))
                self.assertEqual(erreur.exception.http_status, statut)
                self.assertEqual(erreur.exception.code, code)
            get.return_value.status_code = 200
            get.return_value.content = CSV.replace(HEURE, '2000-01-01T00:00:00Z').encode()
            with self.assertRaises(NationalIndisponible) as erreur:
                obtenir_national(maintenant, Path(tmp))
            self.assertEqual(erreur.exception.code, 'autre_heure')
            get.side_effect = requests.Timeout('cle-test-fictive')
            with self.assertRaises(NationalIndisponible) as erreur:
                obtenir_national(maintenant, Path(tmp))
            self.assertNotIn('cle-test-fictive', str(erreur.exception))
            self.assertEqual(list(Path(tmp).glob('*.csv')), [])

    @patch('collecte.requests.get')
    def test_repli_records_pagination_complete(self, get):
        from unittest.mock import Mock
        export = Mock(content=b'stationcode;name;numbikesavailable;coordonnees_geo\n001;;2;\n')
        page1, page2 = Mock(), Mock()
        page1.json.return_value = {'total_count': 2, 'results': [{'stationcode':'001','name':'A','numbikesavailable':2,'coordonnees_geo':{'lat':48.8,'lon':2.3}}]}
        page2.json.return_value = {'total_count': 2, 'results': [{'stationcode':'002','name':'B','numbikesavailable':0,'coordonnees_geo':{'lat':48.9,'lon':2.4}}]}
        get.side_effect = [export, page1, page2]
        with TemporaryDirectory() as tmp:
            frame = pl.read_csv(collecter(Path(tmp)), infer_schema=False)
        self.assertEqual(frame.height, 2)
        self.assertEqual(frame['coordonnees_geo'][0], '48.8, 2.3')
        self.assertEqual(get.call_args.kwargs['params']['offset'], 1)


class TestsPostesRepli(unittest.TestCase):
    @patch.dict(os.environ, {'METEOFRANCE_API_KEY': 'cle-test-fictive'})
    @patch('meteo_national.telecharger')
    @patch('meteo_national.requests.get')
    def test_refus_paquet_repli_reel_et_cache_sans_secret(self, get, telecharger):
        maintenant = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0).isoformat()
        get.return_value.status_code = 403
        get.return_value.json.return_value = {'code': '900908'}
        with TemporaryDirectory() as tmp:
            dossier = Path(tmp)
            source = dossier / 'postes' / 'poste_test.csv'
            source.parent.mkdir()
            source.write_text(CSV.replace(HEURE, maintenant), encoding='utf-8')
            telecharger.return_value = [source]
            frame, fichier = obtenir_national(maintenant, dossier)
            self.assertEqual(frame.height, 1)
            self.assertTrue(fichier.name.startswith('dpobs_postes_'))
            self.assertNotIn('cle-test-fictive', fichier.read_text())
            self.assertEqual(telecharger.call_count, 3)
            self.assertEqual(telecharger.call_args.kwargs['cle'], 'cle-test-fictive')
            telecharger.reset_mock()
            # Retirer la copie de test, qui serait sinon prise pour un paquet national.
            source.unlink()
            get.reset_mock()
            encore, cache = obtenir_national(maintenant, dossier)
            self.assertEqual(cache, fichier)
            self.assertEqual(encore.height, 1)
            telecharger.assert_not_called()
            get.assert_not_called()
            # Un paquet national disponible reste prioritaire sur le cache local limité.
            get.return_value.status_code = 200
            get.return_value.content = CSV.replace(HEURE, maintenant).encode()
            (dossier / 'national_test.csv').write_text(CSV.replace(HEURE, maintenant), encoding='utf-8')
            _, national = obtenir_national(maintenant, dossier)
            self.assertTrue(national.name.startswith('national_'))

    @patch('meteo_national.telecharger')
    def test_aucun_poste_conserve_indisponibilite(self, telecharger):
        from meteo import MeteoInvalide
        telecharger.side_effect = MeteoInvalide('Poste indisponible')
        with TemporaryDirectory() as tmp:
            with self.assertRaises(NationalIndisponible):
                obtenir_postes(HEURE, Path(tmp))
            self.assertEqual(list(Path(tmp).glob('*.csv')), [])


class TestsAPI(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.racine = Path(self.tmp.name)
        (self.racine / 'data').mkdir()
        self.snapshot = self.racine / 'data' / 'snapshot_TEST_20261202.csv'
        pl.DataFrame({'stationcode':['001','002','003'], 'name':['Proche','Loin','Sans position'],
                      'numbikesavailable':[2,0,1], 'collected_at':['2026-12-02T18:04:00Z']*3,
                      'capacity':[35,20,10],
                      'coordonnees_geo':['48.8222, 2.3378','49.5, 2.3',None]}).write_csv(self.snapshot)
        self.meteo = self.racine / 'national_test.csv'
        self.meteo.write_text(CSV, encoding='utf-8')
        self.frame = _lire_texte(CSV, 'DONNEES DE TEST')
        self.env = patch.dict(os.environ, {'METEOFRANCE_CSV_DIR':str(self.racine / 'meteo')})
        self.env.start()
        self.application = creer_application(self.racine)
        self.client = TestClient(self.application)
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.env.stop()
        self.tmp.cleanup()

    def terminer(self, job):
        for _ in range(500):
            resultat = self.client.get('/jobs/'+job['id']).json()
            if resultat['state'] not in ('collecte_en_cours','enrichissement_en_cours'):
                return resultat
            time.sleep(.01)
        self.fail('Traitement bloqué')

    def creer(self):
        with patch('services.collecter', return_value=self.snapshot), patch('services.obtenir_national', return_value=(self.frame,self.meteo)):
            reponse = self.client.post('/snapshots', json={'rayon_km':10})
            self.assertEqual(reponse.status_code, 202)
            return self.terminer(reponse.json())

    def test_routes_couches_csv_et_persistance(self):
        self.assertEqual(self.client.get('/health').status_code, 200)
        self.assertEqual(self.client.get('/snapshots/latest').status_code, 404)
        travail = self.creer()
        self.assertEqual(travail['state'], 'termine')
        r = self.client.get('/snapshots/latest')
        self.assertEqual(r.status_code, 200)
        resultat = r.json()
        self.assertEqual(resultat['matched_count'], 1)
        self.assertEqual(resultat['unmatched_count'], 2)
        self.assertNotIn('_weather_files', resultat)
        couches = self.client.get('/snapshots/'+resultat['id']+'/layers').json()
        self.assertEqual(len(couches['velib']), 2)
        self.assertEqual(len(couches['meteo']), 1)
        self.assertEqual(couches['meteo'][0]['temperature_c'], 8.5)
        self.assertEqual(couches['velib'][1]['meteo_statut'], 'hors_rayon')
        self.assertEqual(self.client.get(resultat['csv_url']).status_code, 200)
        self.assertEqual(self.client.get(resultat['map_url']).status_code, 200)
        self.assertEqual(self.client.get('/static/vendor/leaflet.js').status_code, 200)
        self.assertEqual(pl.read_csv(self.application.state.service.csv_path(resultat['id'])).height, 3)
        self.assertEqual(ServiceSnapshots(self.racine).latest()['id'], resultat['id'])
        stats = self.client.get('/snapshots/' + resultat['id'] + '/stats')
        self.assertEqual(stats.status_code, 200)
        self.assertEqual(stats.json()['station_count'], 3)  # Inclut la borne sans position.
        self.assertEqual(stats.json()['known_availability_count'], 3)
        self.assertEqual(stats.json()['available_bikes'], 3)
        self.assertEqual(stats.json()['empty_count'], 1)
        self.assertAlmostEqual(stats.json()['empty_share_pct'], 100 / 3)
        self.assertEqual(stats.json()['weather_matched_count'], 1)
        self.assertIsNone(stats.json()['rain_groups'][0]['empty_share_pct'])  # rr1=-0.1 invalide.
        self.assertEqual(stats.json()['temperature_bins'][1]['mean_bikes'], 2)
        self.assertEqual(stats.json()['collected_at'], resultat['collected_at'])
        self.assertEqual(len(stats.json()['capacity_points']), 3)
        self.assertEqual(stats.json()['capacity_points'][2]['capacity'], 10)  # Sans position, conservée.
        self.assertEqual(len(stats.json()['temperature_points']), 1)
        self.assertAlmostEqual(stats.json()['temperature_points'][0]['fill_rate_pct'], 2 / 35 * 100)
        self.assertEqual(stats.json()['temperature_weather_station_count'], 1)

    def test_echec_conserve_dernier_resultat(self):
        self.creer()
        ancien = self.client.get('/snapshots/latest').json()
        with patch('services.collecter', side_effect=requests.Timeout('cle-secrete-a-ne-pas-afficher')):
            job = self.terminer(self.client.post('/snapshots').json())
        self.assertEqual(job['state'], 'erreur')
        self.assertNotIn('cle-secrete', json.dumps(job))
        self.assertEqual(self.client.get('/snapshots/latest').json(), ancien)

    def test_refus_paquet_expose_statut_et_code_sans_secret(self):
        refus = NationalIndisponible('Paquet Observations HTTP 403 (code 900908). Abonnement requis.', 'autorisation', 403, '900908')
        with patch('services.collecter', return_value=self.snapshot), patch('services.obtenir_national', side_effect=refus):
            job = self.terminer(self.client.post('/snapshots').json())
        resultat = self.client.get('/snapshots/' + job['snapshot_id']).json()
        self.assertEqual(resultat['state'], 'meteo_indisponible')
        self.assertEqual(resultat['weather_http_status'], 403)
        self.assertEqual(resultat['weather_gateway_code'], '900908')
        self.assertEqual(resultat['velib_count'], 3)
        self.assertEqual(resultat['weather_count'], 0)
        self.assertEqual(len(self.client.get('/snapshots/' + job['snapshot_id'] + '/layers').json()['velib']), 2)
        with patch('backend.routes.source_cle', return_value='meteo_secret.py'):
            health = self.client.get('/health').json()
        self.assertEqual(health['meteo_key_source'], 'meteo_secret.py')
        self.assertEqual(set(health), {'status', 'service', 'meteo_key_source'})

    def test_retry_meme_snapshot_un_seul_csv(self):
        with patch('services.collecter', return_value=self.snapshot), patch('services.obtenir_national', side_effect=NationalIndisponible('Pas encore publiée', 'non_publiee')):
            job = self.terminer(self.client.post('/snapshots').json())
        self.assertEqual(job['state'], 'meteo_indisponible')
        avant = self.client.get('/snapshots/' + job['snapshot_id'] + '/stats').json()
        self.assertEqual(avant['weather_matched_count'], 0)
        self.assertEqual(len(avant['capacity_points']), 3)
        self.assertEqual(avant['temperature_points'], [])
        with patch('services.collecter') as collecte, patch('services.obtenir_national', return_value=(self.frame,self.meteo)):
            retry = self.terminer(self.client.post('/snapshots/'+job['snapshot_id']+'/enrich').json())
        collecte.assert_not_called()
        self.assertEqual(retry['snapshot_id'], job['snapshot_id'])
        self.assertEqual(retry['state'], 'termine')
        self.assertEqual(len(list((self.racine / 'outputs/enrichis').glob('*.csv'))), 1)
        apres = self.client.get('/snapshots/' + job['snapshot_id'] + '/stats').json()
        self.assertEqual(apres['snapshot_id'], avant['snapshot_id'])
        self.assertEqual(apres['collected_at'], avant['collected_at'])
        self.assertNotEqual(apres['enriched_at'], avant['enriched_at'])
        self.assertEqual(apres['weather_matched_count'], 1)
        self.assertEqual(apres['temperature_bins'][1]['station_count'], 1)
        self.assertEqual(len(apres['capacity_points']), 3)
        self.assertEqual(len(apres['temperature_points']), 1)

    def test_couverture_locale_explicite_dans_api_et_graphiques(self):
        fichier = self.racine / 'dpobs_postes_TEST.csv'
        fichier.write_text(CSV, encoding='utf-8')
        with patch('services.collecter', return_value=self.snapshot), patch('services.obtenir_national', return_value=(self.frame, fichier)):
            job = self.terminer(self.client.post('/snapshots').json())
        resultat = self.client.get('/snapshots/' + job['snapshot_id']).json()
        self.assertEqual(resultat['state'], 'termine')
        self.assertEqual(resultat['weather_scope'], 'postes_locaux')
        self.assertIn('Couverture locale', resultat['message'])
        self.assertIn('403', resultat['message'])
        stats = self.client.get('/snapshots/' + job['snapshot_id'] + '/stats').json()
        self.assertEqual(len(stats['temperature_points']), 1)
        self.assertEqual(stats['weather_matched_count'], 1)

    def test_double_appui_et_idempotence(self):
        porte = Event()
        def attendre(dossier):
            porte.wait(5)
            return self.snapshot
        with patch('services.collecter', side_effect=attendre) as collecte, patch('services.obtenir_national', return_value=(self.frame,self.meteo)):
            try:
                a = self.client.post('/snapshots', headers={'Idempotency-Key':'test1'}).json()
                b = self.client.post('/snapshots', headers={'Idempotency-Key':'test2'}).json()
                self.assertEqual(a['id'], b['id'])
            finally:
                porte.set()
            self.terminer(a)
            c = self.client.post('/snapshots', headers={'Idempotency-Key':'test1'}).json()
            self.assertEqual(a['id'], c['id'])
            self.assertEqual(collecte.call_count, 1)

    def test_validation_et_absence_de_positions(self):
        self.assertEqual(self.client.post('/snapshots',json={'rayon_km':-1}).status_code, 422)
        self.assertEqual(self.client.get('/jobs/inconnu').status_code, 404)
        self.assertEqual(self.client.get('/snapshots/inconnu').status_code, 404)
        self.assertEqual(self.client.get('/snapshots/inconnu/stats').status_code, 404)
        self.assertEqual(self.client.post('/snapshots/inconnu/enrich').status_code, 404)
        frame = pl.read_csv(self.snapshot).drop('coordonnees_geo')
        frame.write_csv(self.snapshot)
        self.creer()
        r = self.client.get('/snapshots/latest').json()
        self.assertEqual(r['located_count'],0)
        self.assertIn('Aucun emplacement',r['message'])
        self.assertEqual(self.client.get('/snapshots/'+r['id']+'/layers').json()['velib'],[])


if __name__ == '__main__':
    unittest.main()
