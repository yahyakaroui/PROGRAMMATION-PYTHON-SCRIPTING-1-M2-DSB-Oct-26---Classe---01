"""Clés fictives uniquement : priorité, valeur absente et utilisation côté Python."""
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType
import unittest
from unittest.mock import patch

from meteo_national import NationalIndisponible, lire_cle, obtenir_national, source_cle


def module_secret(valeur):
    module = ModuleType('meteo_secret')
    module.METEOFRANCE_API_KEY = valeur
    return module


class TestsSecretMeteo(unittest.TestCase):
    def test_environnement_prioritaire(self):
        with patch.dict(os.environ, {'METEOFRANCE_API_KEY': '  cle-env-fictive  '}), patch.dict(sys.modules, {'meteo_secret': module_secret('cle-locale-fictive')}):
            self.assertEqual(lire_cle(), 'cle-env-fictive')
            self.assertEqual(source_cle(), 'environnement METEOFRANCE_API_KEY')

    def test_repli_local_si_environnement_absent_vide_ou_placeholder(self):
        for valeur in (None, '', '  ', "COLLE_TA_NOUVELLE_CLE_ICI"):
            with self.subTest(valeur=valeur), patch.dict(os.environ, {}, clear=True), patch.dict(sys.modules, {'meteo_secret': module_secret(' cle-locale-fictive ')}):
                if valeur is not None:
                    os.environ['METEOFRANCE_API_KEY'] = valeur
                self.assertEqual(lire_cle(), 'cle-locale-fictive')
                self.assertEqual(source_cle(), 'meteo_secret.py')

    def test_fichier_absent_ou_valeur_locale_absente(self):
        for module in (None, module_secret(''), module_secret('  '), module_secret("COLLE_TA_NOUVELLE_CLE_ICI"), module_secret(None)):
            with self.subTest(module=module), patch.dict(os.environ, {}, clear=True), patch.dict(sys.modules, {'meteo_secret': module}):
                self.assertIsNone(lire_cle())
                self.assertEqual(source_cle(), 'aucune')

    @patch('meteo_national.requests.get')
    def test_cle_locale_uniquement_dans_entete(self, get):
        get.return_value.status_code = 403
        get.return_value.json.return_value = {'code': '900908', 'description': 'cle-locale-fictive'}
        with TemporaryDirectory() as tmp, patch.dict(os.environ, {}, clear=True), patch.dict(sys.modules, {'meteo_secret': module_secret('cle-locale-fictive')}):
            with self.assertRaises(NationalIndisponible) as erreur:
                obtenir_national(datetime.now(timezone.utc).isoformat(), Path(tmp))
            self.assertEqual(get.call_args.kwargs['headers'], {'apikey': 'cle-locale-fictive'})
            self.assertNotIn('cle-locale-fictive', str(erreur.exception))
            self.assertEqual(erreur.exception.gateway_code, '900908')
            self.assertEqual(erreur.exception.http_status, 403)
            self.assertIn('DPObs/v2', str(erreur.exception))
            self.assertIn('après la souscription', str(erreur.exception))
            self.assertNotIn('cle-locale-fictive', str(get.call_args.kwargs['params']))
            self.assertEqual(list(Path(tmp).iterdir()), [])

    @patch('meteo_national.lire_cle', side_effect=AssertionError('La lecture du CSV ne doit pas demander de clé'))
    @patch('meteo_national.requests.get')
    def test_csv_en_cache_sans_lecture_de_cle(self, get, cle):
        with TemporaryDirectory() as tmp:
            dossier = Path(tmp)
            (dossier / 'national_test.csv').write_text('geo_id_insee;lat;lon;validity_time;t\n75114001;48.82;2.33;2026-12-02T18:00:00Z;281.65\n', encoding='utf-8')
            frame, fichier = obtenir_national('2026-12-02T18:04:00Z', dossier)
            self.assertEqual(frame.height, 1)
        get.assert_not_called()
        cle.assert_not_called()

    @patch('meteo_national.requests.get')
    def test_code_passerelle_invalide_non_propage(self, get):
        get.return_value.status_code = 403
        get.return_value.json.return_value = {'code': 'secret-fictif', 'message': 'secret-fictif'}
        with TemporaryDirectory() as tmp, patch.dict(os.environ, {'METEOFRANCE_API_KEY': 'cle-fictive'}):
            with self.assertRaises(NationalIndisponible) as erreur:
                obtenir_national(datetime.now(timezone.utc).isoformat(), Path(tmp))
        self.assertIsNone(erreur.exception.gateway_code)
        self.assertNotIn('secret-fictif', str(erreur.exception))


if __name__ == '__main__':
    unittest.main()
