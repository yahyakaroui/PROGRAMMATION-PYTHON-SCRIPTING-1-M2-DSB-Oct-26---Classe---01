# L’Alerte Vélib’

Projet Python pour trois étudiants : comparer deux relevés de disponibilité et afficher en rouge les stations passées à zéro vélo. Un **snapshot** est une photographie des données à un moment donné, enregistrée dans un CSV distinct.

## Installation sous Windows / PowerShell

Dans le terminal VS Code ouvert à la racine du projet (les chemins avec espaces sont pris en charge) :

```powershell
# L'environnement .venv existe déjà : inutile de le recréer.
& '.\.venv\Scripts\python.exe' -m pip install -r requirements.txt
& '.\.venv\Scripts\python.exe' -m pip list
& '.\.venv\Scripts\python.exe' -m pip check
```

Toutes les installations et exécutions utilisent explicitement `.venv`. Aucun code du projet n'y est placé. Dépendances : requests (HTTP), Polars (DataFrames), Rich (terminal). Les tests utilisent unittest, fourni avec Python. La réalisation a été vérifiée avec Python 3.15.

`chardet` fournit à Requests un détecteur d'encodage compatible : le paquet `charset_normalizer` initialement présent dans cet environnement échouait au chargement de sa DLL. Le CSV source est explicitement décodé en UTF-8. L'ajout de chardet permet l'import de Requests sans avertissement, sans modifier manuellement `.venv`.

## Commandes

```powershell
& '.\.venv\Scripts\python.exe' main.py snapshot
& '.\.venv\Scripts\python.exe' main.py alert 'data\ancien.csv' 'data\recent.csv'
& '.\.venv\Scripts\python.exe' main.py demo
& '.\.venv\Scripts\python.exe' -m unittest discover -s tests -v
```

`ancien.csv` et `recent.csv` sont des exemples : remplacez-les par les noms réellement affichés par les collectes. Pour voir les fichiers : `Get-ChildItem .\data\*.csv`.

Pour une comparaison réelle, lancez `snapshot`, attendez quelques minutes, puis relancez `snapshot`. Copiez les deux chemins affichés dans la commande `alert`, le plus ancien en premier. Le programme utilise cet ordre fourni ; il ne réordonne pas les fichiers. Les dates source peuvent différer d'une station à l'autre ou rester inchangées entre deux collectes.

La commande `demo` fonctionne immédiatement sans réseau. Elle écrit des relevés **fictifs** dans `outputs/demo/`, séparément des vrais snapshots de `data/`. Elle montre 3 → 0, 0 → 0, 4 → 2, 0 → 5, une valeur manquante et une station absente. Ses alertes sont également journalisées, après une ligne INFO identifiant la démonstration.

`export_velib.py` est conservé comme raccourci de `main.py snapshot`. Les dossiers de sortie sont toujours créés à côté de `main.py`. Les arguments de fichiers relatifs sont résolus depuis le répertoire courant du terminal. Les échecs retournent un code non nul, consultable dans PowerShell avec `$LASTEXITCODE`.

## Source et format

Source officielle : [Disponibilité en temps réel, Paris Data](https://opendata.paris.fr/explore/dataset/velib-disponibilite-en-temps-reel/).

Export : `https://opendata.paris.fr/api/explore/v2.1/catalog/datasets/velib-disponibilite-en-temps-reel/exports/csv`, avec `limit=-1`, `use_labels=false`, `delimiter=;`. Il s'agit de l'export complet, sans limite aux premiers résultats. Requests utilise un timeout de connexion de 10 secondes et de lecture de 45 secondes, et vérifie le statut HTTP.

La réponse réelle vérifiée le 16 octobre 2026 contenait 1 519 stations et notamment `stationcode`, `name`, `numbikesavailable`, `mechanical`, `ebike`, `duedate`. Le nombre de stations peut évoluer. `numbikesavailable` est le total disponible ; on ne se limite pas aux vélos mécaniques ou électriques.

Les snapshots locaux sont en UTF-8, séparés par des virgules. Toutes les colonnes source sont conservées. `collected_at` ajoute l'heure de collecte UTC avec fuseau ; `duedate` conserve la date source. Les noms de fichiers comportent date UTC, microsecondes et suffixe aléatoire, sans caractère interdit sous Windows. L'ouverture exclusive empêche tout écrasement.

Le lecteur impose `stationcode`, `name`, `numbikesavailable`, `collected_at`. Les identifiants sont lus comme chaînes (par exemple `001` conserve ses zéros). Les identifiants vides ou dupliqués, noms vides, nombres négatifs, décimaux ou non numériques, dates sans fuseau et CSV mal formés sont refusés. Une cellule de nombre vide est traitée explicitement comme **manquante**, jamais comme zéro. `duedate` est facultative, mais doit être une date avec fuseau si renseignée.

## Jointure et alerte

Polars effectue une vraie jointure complète (`how="full"`, `validate="1:1"`) sur **stationcode**. Le nom et l'ordre des lignes ne participent pas à la correspondance. La jointure complète permet aussi de repérer les stations présentes dans un seul relevé.

Une station est comparable si elle figure dans les deux relevés et si les deux nombres sont renseignés. Une seule condition produit une alerte :

```text
numbikesavailable_avant > 0 ET numbikesavailable_apres == 0
```

0 → 0, 0 → positif et positif → positif ne déclenchent rien. Les stations absentes et les valeurs manquantes sont signalées séparément et comptées une fois par identifiant comme non comparables. Le résumé donne le nombre de stations comparées, d'alertes et de stations non comparables.

Rich affiche les alertes en rouge dans un terminal compatible, avec identifiant, nom récent, nombres avant/après et heures des deux collectes. En cas de redirection, Rich adapte automatiquement les couleurs. Les exports `outputs/alertes_*.csv` conservent également les deux dates source. Un fichier avec en-têtes est créé même sans alerte.

Le module standard logging écrit dans `logs/alertes.log` en UTF-8 : INFO pour les opérations normales, un véritable WARNING par station passée à zéro et ERROR pour les échecs. Les dates du journal sont en UTC (suffixe Z). Aucune séquence de couleur n'est ajoutée au journal.

## Fichiers et répartition à trois

| Fichier | Rôle |
| --- | --- |
| `collecte.py` | HTTP, sauvegarde de tous les relevés, chemins uniques |
| `comparaison.py` | Lecture, validation, jointure Polars et détection |
| `restitution.py` | Affichage Rich, journalisation, export CSV |
| `main.py` | Argparse, commandes et démonstration fictive |
| `export_velib.py` | Raccourci de collecte conservé |
| `tests/test_projet.py` | Tests automatisés hors réseau |
| `requirements.txt` | Dépendances directes avec versions |
| `.gitignore` | Exclusion de .venv, caches et fichiers générés |

Répartition équilibrée :

1. Collecte API et sauvegarde des snapshots.
2. Validation, jointure Polars et détection.
3. Affichage, logs, exports et préparation de la démonstration.

L'intégration et la compréhension de l'ensemble restent communes. Chaque personne doit pouvoir expliquer la condition d'alerte et le rôle de la jointure.

## Tests et limites

Les tests couvrent les quatre transitions, l'ordre des lignes, les absences, les valeurs manquantes, les fichiers invalides, les identifiants texte et dupliqués, l'export vide, le niveau WARNING, l'absence de couleur dans les logs, les paramètres d'export et un échec réseau simulé. Ils utilisent des dossiers temporaires et des réponses HTTP simulées, sans modifier les vrais snapshots.

Deux snapshots révèlent une transition **entre deux relevés**, sans indiquer l'heure exacte du passage à zéro ni les variations intermédiaires. Les données source peuvent être décalées par rapport à la collecte. Les stations absentes ou sans nombre connu ne permettent pas de conclure. Une comparaison répétée produit à nouveau les mêmes alertes et événements WARNING : il n'y a pas de surveillance permanente ni de dédoublonnage historique.

Pour l'oral : « Nous collectons toutes les stations et conservons les identifiants texte. Nous validons deux fichiers, puis Polars les joint sur le code unique. Nous retenons uniquement les stations qui avaient au moins un vélo et en ont maintenant zéro. Rich les affiche en rouge ; logging enregistre un WARNING et un CSV conserve le résultat. Les données inconnues sont exclues de la comparaison et signalées. »
