"""Vérifier le backend lancé avec sa clé, sans jamais accéder à cette clé."""
import argparse
import json
from pathlib import Path
import time
from uuid import uuid4
from urllib.parse import quote

import requests


def verifier(url, nouveau=False, snapshot_id=None):
    session = requests.Session()
    def api(path, body=None):
        r = session.get(url + path, timeout=20) if body is None else session.post(url + path, json=body, headers={"Idempotency-Key": uuid4().hex}, timeout=20)
        r.raise_for_status()
        return r.json()
    health = api('/health')
    print("Health :", health['status'])
    print("Source de cle du backend :", health.get('meteo_key_source', 'non exposee ; redemarrez le backend avec la version actuelle'))
    dernier = session.get(url + '/snapshots/latest', timeout=20)
    if snapshot_id:
        snapshot = api('/snapshots/' + quote(snapshot_id, safe=''))
        path = '/snapshots/' + snapshot['id'] + '/enrich'
    elif not nouveau and dernier.status_code == 200:
        snapshot = dernier.json()
        path = '/snapshots/' + snapshot['id'] + '/enrich'
    else:
        path = '/snapshots'
    travail = api(path, {'rayon_km': 10})
    dernier_etat = None
    for _ in range(240):
        travail = api('/jobs/' + travail['id'])
        if travail['state'] != dernier_etat:
            print('État :', travail['state'])
            dernier_etat = travail['state']
        if travail['state'] in ('termine', 'meteo_indisponible', 'erreur'):
            break
        time.sleep(1)
    if travail['state'] == 'erreur' or not travail.get('snapshot_id'):
        print(travail['message'])
        return 1
    resultat = api('/snapshots/' + travail['snapshot_id'])
    couches = api('/snapshots/' + travail['snapshot_id'] + '/layers')
    resultat['velib_markers'] = len(couches['velib'])
    resultat['weather_markers'] = len(couches['meteo'])
    resultat['validation_meteo_reelle'] = resultat['state'] == 'termine' and resultat['weather_count'] > 0
    rapport = Path(__file__).resolve().parents[1] / 'outputs' / 'validation_mobile' / 'dernier_test_reel.json'
    rapport.parent.mkdir(parents=True, exist_ok=True)
    rapport.write_text(json.dumps(resultat, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(resultat, ensure_ascii=True, indent=2))
    print('Carte :', url + resultat['map_url'])
    return 0 if resultat['validation_meteo_reelle'] else 2


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--api-url', default='http://127.0.0.1:8000')
    choix = parser.add_mutually_exclusive_group()
    choix.add_argument('--nouveau', action='store_true', help='Créer un relevé ; sinon réenrichir le dernier')
    choix.add_argument('--snapshot', help='Réenrichir exactement cet identifiant existant, sans nouvelle collecte')
    args = parser.parse_args()
    try:
        raise SystemExit(verifier(args.api_url.rstrip('/'), args.nouveau, args.snapshot))
    except requests.RequestException:
        print('Backend inaccessible ou requête HTTP refusée. Ouvrez /health et vérifiez le terminal Python.')
        raise SystemExit(1)
