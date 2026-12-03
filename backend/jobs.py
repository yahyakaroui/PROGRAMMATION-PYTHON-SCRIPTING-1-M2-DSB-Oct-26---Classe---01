"""Une seule opération à la fois, dédoublonnée même si le téléphone réessaie."""
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from uuid import uuid4
import logging

from services import ServiceSnapshots


class Travaux:
    def __init__(self, service: ServiceSnapshots):
        self.service = service
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="velib")
        self.verrou = Lock()
        self.travaux = {}
        self.cles = {}
        self.actif = None

    def demarrer(self, rayon=10.0, snapshot_id=None, cle=None):
        snapshot = self.service.chemin_snapshot(snapshot_id) if snapshot_id else None
        with self.verrou:
            if cle and cle in self.cles:
                return dict(self.travaux[self.cles[cle]])
            if self.actif:
                return dict(self.travaux[self.actif])
            identifiant = uuid4().hex
            r = {"id": identifiant, "state": "enrichissement_en_cours" if snapshot else "collecte_en_cours",
                 "snapshot_id": snapshot_id, "message": "Opération en cours…"}
            self.travaux[identifiant] = r
            if cle:
                self.cles[cle] = identifiant
            self.actif = identifiant
            self.pool.submit(self.executer, identifiant, snapshot, rayon)
            return dict(r)

    def lire(self, identifiant):
        with self.verrou:
            return dict(self.travaux[identifiant])

    def executer(self, identifiant, snapshot, rayon):
        def progression(state, sid):
            with self.verrou:
                self.travaux[identifiant].update(state=state, snapshot_id=sid)
        try:
            r = self.service.traiter(snapshot, rayon, progression=progression)
            resultat = {"state": r["state"], "snapshot_id": r["id"], "message": r["message"]}
            logging.getLogger("alerte_backend").info("Snapshot %s : %s ; %s postes ; %s/%s bornes associées", r["id"], r["state"], r["weather_count"], r["matched_count"], r["velib_count"])
        except Exception:
            # Ne jamais envoyer une exception brute (HTTP, chemins, secrets) au téléphone/logs.
            resultat = {"state": "erreur", "message": "Échec de collecte ou de préparation. Le dernier résultat réussi est conservé. Vérifiez le réseau et les CSV locaux, puis réessayez."}
            logging.getLogger("alerte_backend").error("Travail %s échoué ; dernier résultat conservé", identifiant)
        with self.verrou:
            self.travaux[identifiant].update(resultat)
            self.actif = None
