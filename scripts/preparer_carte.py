"""Télécharger les bibliothèques publiques de carte, servies ensuite localement."""
from pathlib import Path
import requests

DOSSIER = Path(__file__).resolve().parents[1] / "backend" / "static" / "vendor"
FICHIERS = {
    **{f: f"https://unpkg.com/leaflet@1.9.4/dist/{f}" for f in ["leaflet.css", "leaflet.js", "images/layers.png", "images/layers-2x.png", "images/marker-icon.png", "images/marker-icon-2x.png", "images/marker-shadow.png"]},
    **{f: f"https://unpkg.com/leaflet.markercluster@1.5.3/dist/{f}" for f in ["MarkerCluster.css", "MarkerCluster.Default.css", "leaflet.markercluster.js"]},
    "LICENSE-leaflet": "https://unpkg.com/leaflet@1.9.4/LICENSE",
    "LICENSE-markercluster": "https://unpkg.com/leaflet.markercluster@1.5.3/MIT-LICENCE.txt",
}

if __name__ == "__main__":
    for nom, url in FICHIERS.items():
        chemin = DOSSIER / nom
        chemin.parent.mkdir(parents=True, exist_ok=True)
        reponse = requests.get(url, timeout=(10, 30))
        reponse.raise_for_status()
        chemin.write_bytes(reponse.content)
    print("Bibliothèques Leaflet locales prêtes.")
