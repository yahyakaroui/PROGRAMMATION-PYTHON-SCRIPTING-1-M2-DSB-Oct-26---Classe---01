"""Calculs purs : aucune donnée de démonstration écrite dans les snapshots réels."""
import unittest

from statistiques import calculer_statistiques


def station(velos, pluie=None, temperature=None, statut="ok"):
    return {"numbikesavailable": velos, "precipitations_mm": pluie,
            "temperature_c": temperature, "meteo_statut": statut}


class TestsStatistiques(unittest.TestCase):
    def test_denominators_and_missing_availability(self):
        r = calculer_statistiques([station(0, 1, 8), station(4, 0, 8), station(None, 1, 8)])
        self.assertEqual((r['station_count'], r['known_availability_count'], r['unknown_availability_count']), (3, 2, 1))
        self.assertEqual(r['available_bikes'], 4)
        self.assertEqual((r['empty_count'], r['empty_share_pct']), (1, 50))
        self.assertEqual(r['weather_matched_count'], 3)
        self.assertEqual([g['empty_share_pct'] for g in r['rain_groups']], [100, 0])
        self.assertEqual(r['temperature_bins'][1]['mean_bikes'], 2)
        self.assertEqual(r['temperature_bins'][1]['station_count'], 2)

    def test_invalid_rain_is_excluded_independently_of_temperature(self):
        r = calculer_statistiques([station(0, p, 12) for p in (None, '', -0.1, 'NaN', 'inf', 'invalide')])
        self.assertTrue(all(g['station_count'] == 0 and g['empty_share_pct'] is None for g in r['rain_groups']))
        self.assertEqual(r['temperature_bins'][2]['station_count'], 6)
        self.assertEqual(r['temperature_bins'][2]['mean_bikes'], 0)

    def test_temperature_boundaries_and_empty_bins(self):
        r = calculer_statistiques([station(i, 0, t) for i, t in enumerate((-8, 5, 10, 15, 20))])
        self.assertEqual([b['mean_bikes'] for b in r['temperature_bins']], [0, 1, 2, 3, 4])
        self.assertTrue(all(b['station_count'] == 1 for b in r['temperature_bins']))
        r = calculer_statistiques([station(3, 0, None), station(2, 0, 'NaN')])
        self.assertTrue(all(b['mean_bikes'] is None for b in r['temperature_bins']))
        self.assertIsNone(r['rain_groups'][0]['empty_share_pct'])
        self.assertEqual(r['rain_groups'][1]['empty_share_pct'], 0)

    def test_no_weather_keeps_velib_and_excludes_unassociated_measures(self):
        r = calculer_statistiques([station(0, 1, 12, 'hors_rayon'), station(5, 0, 8, 'coordonnees_invalides')])
        self.assertEqual((r['station_count'], r['available_bikes'], r['weather_matched_count']), (2, 5, 0))
        self.assertEqual(r['empty_share_pct'], 50)
        self.assertTrue(all(g['empty_share_pct'] is None for g in r['rain_groups']))

    def test_no_known_availability_is_not_zero_bikes_or_zero_percent(self):
        r = calculer_statistiques([station(v, 1, 10) for v in (None, '', -1, 1.5, 'NaN', 'inf', True, 'abc')])
        self.assertEqual(r['known_availability_count'], 0)
        self.assertEqual(r['unknown_availability_count'], 8)
        self.assertIsNone(r['available_bikes'])
        self.assertIsNone(r['empty_share_pct'])
        self.assertTrue(all(g['station_count'] == 0 for g in r['rain_groups']))

    def test_empty_snapshot_and_string_csv_values(self):
        r = calculer_statistiques([])
        self.assertEqual(r['station_count'], 0)
        self.assertIsNone(r['empty_share_pct'])
        r = calculer_statistiques([station('0', '0', '10'), station('6', '1.2', '10')])
        self.assertEqual(r['available_bikes'], 6)
        self.assertEqual(r['temperature_bins'][2]['mean_bikes'], 3)

    def test_capacity_points_keep_source_values_without_weather(self):
        rows = [{**station(b, statut='aucune_observation_horaire'), 'stationcode': str(i),
                 'name': f'Station {i}', 'capacity': c}
                for i, (c, b) in enumerate([(35, 12), (0, 0), (None, 4), (-1, 0), (2.5, 1), ('NaN', 3), (10, None)])]
        r = calculer_statistiques(rows)
        self.assertEqual([(p['capacity'], p['numbikesavailable']) for p in r['capacity_points']], [(35, 12), (0, 0)])
        self.assertEqual(r['capacity_points'][0]['name'], 'Station 0')
        self.assertEqual(r['temperature_points'], [])
        self.assertEqual(r['temperature_weather_station_count'], 0)
        self.assertEqual(r['station_count'], 7)

    def test_temperature_scatter_real_observations_and_shared_stations(self):
        rows = [{**station(b, temperature=t), 'stationcode': str(i), 'capacity': c,
                 'meteo_station_id': poste, 'meteo_station_nom': f'Poste {poste}'}
                for i, (c, b, t, poste) in enumerate([
                    (20, 5, -2, '001'), (10, 0, -2, '001'), (10, 12, 15, '002'),
                    (0, 0, 10, '001'), (20, None, 10, '001'), (20, 5, None, '001'),
                    (20, 5, 'inf', '001'), (20, 5, 10, None),
                ])]
        r = calculer_statistiques(rows)
        self.assertEqual([p['fill_rate_pct'] for p in r['temperature_points']], [25, 0, 120])
        self.assertEqual(r['temperature_weather_station_count'], 2)
        self.assertEqual(r['temperature_points'][0]['temperature_c'], -2)
        self.assertEqual(r['temperature_points'][0]['meteo_station_id'], '001')
        self.assertEqual(r['temperature_points'][0]['meteo_station_nom'], 'Poste 001')

    def test_temperature_scatter_excludes_demonstration_and_unassociated_data(self):
        base = {**station(2, temperature=12), 'capacity': 10, 'meteo_station_id': '001'}
        for flag in (True, 'true', 'True', '1'):
            r = calculer_statistiques([{**base, 'meteo_demonstration': flag}])
            self.assertEqual(len(r['capacity_points']), 1)
            self.assertEqual(r['temperature_points'], [])
        r = calculer_statistiques([{**base, 'meteo_statut': 'hors_rayon'}])
        self.assertEqual(r['temperature_points'], [])


if __name__ == '__main__':
    unittest.main()
