# L’Alerte Vélib’ — backend Python et application Expo Go

## Carte et tableau de bord

En cas de refus **403 / 900908** du paquet national, le backend tente désormais
les observations horaires **DPObs/v2** des trois postes déjà configurés :
Montsouris, Le Bourget et Orly. Il utilise la même clé côté Python, uniquement si
cette API est autorisée. Les données doivent correspondre exactement à l'heure
du relevé. La portée `weather_scope=postes_locaux` et un message explicite
signalent cette couverture limitée ; les bornes hors du rayon gardent une météo
inconnue. Les CSV réels sont conservés dans `data/meteo/national/` avec le préfixe
`dpobs_postes_`, et les réponses individuelles dans le sous-dossier `postes/`.
Un paquet national réel déjà en cache reste prioritaire. Le refus national reste
visible dans les détails. Si les deux API échouent, l'indisponibilité est
conservée : aucune observation n'est simulée et aucune autre heure n'est utilisée.

La section **Graphiques**, sous les KPI, propose deux nuages interactifs :

- **Capacité et vélos disponibles** : une station par point lorsque `capacity`
  et `numbikesavailable` sont connus. Les stations vides sont rouges. Le champ
  `capacity` est déjà conservé depuis la source Paris Data dans les snapshots
  et CSV enrichis ; aucune capacité n'est inventée ou déduite des places libres.
- **Température et disponibilité** : température réelle du poste associé en X,
  `numbikesavailable / capacity × 100` en Y, uniquement avec capacité positive,
  disponibilité connue, statut météo `ok`, température finie et identifiant du
  poste renseigné. La météo de démonstration est exclue. Les taux supérieurs à
  100 % éventuellement présents dans la source restent visibles, sans écrêtage.

Les points sont semi-transparents. Le toucher affiche les valeurs et le nom de
la station ; le second graphique ajoute la température et le poste utilisé.
« Explorer les stations » permet aussi de consulter les valeurs, et « Station
suivante » donne accès aux stations superposées. Le graphique météo indique les
effectifs de stations représentées et de postes distincts. Sans observation
admissible, il affiche « Graphique météo indisponible ». Le graphique de capacité
reste utilisable sans météo. Les sélections sont réinitialisées à chaque nouvelle
version du snapshot. La comparaison ne démontre aucun effet causal.

Les tableaux `capacity_points` et `temperature_points` ainsi que le nombre de
postes distincts sont fournis par la route `/stats` existante, à partir du CSV
complet. L'affichage utilise `react-native-svg` installé par `expo install` pour
la version Expo Go du projet. Après cette mise à jour, arrêter **son** backend
avec Ctrl+C puis le relancer ; ne pas lancer deux instances sur le port 8000.

La carte reste l’accueil. Les deux onglets du bas et les glissements horizontaux
sur l’en-tête, les commandes ou le tableau de bord permettent de changer de page.
Le glissement dans Leaflet déplace uniquement la carte. La carte reste montée et
la navigation ne lance aucune collecte. Expo Router utilise les dépendances
compatibles SDK 58 installées par `expo install` (réinstaller avec `npm.cmd ci`).

`GET /snapshots/{id}/stats` calcule les indicateurs sur **toutes** les lignes du
CSV enrichi, y compris les stations sans coordonnées. Les calculs sont centralisés
dans `statistiques.py`. Une disponibilité absente ou invalide est inconnue ; la
part de stations vides utilise seulement les disponibilités connues. Si aucune
disponibilité n’est connue, le total de vélos et la part sont `null`.

Les comparaisons utilisent une disponibilité connue et une mesure associée avec
`meteo_statut=ok`. Pluie mesurée : précipitations finies > 0 mm ; pas de pluie
mesurée : exactement 0 mm ; valeurs absentes, négatives ou invalides exclues.
Températures : < 5, [5,10[, [10,15[, [15,20[, ≥ 20 °C. Un groupe vide renvoie
`null`, affiché « Données insuffisantes ». Ces comparaisons descriptives ne
démontrent pas de causalité. Aucun « Passage à zéro » n’est calculé ici.

Un état partagé charge le snapshot et ses statistiques pour les deux pages.
Une collecte et un réessai météo rechargent les statistiques et la carte ; changer
de page n’appelle pas l’API de collecte. Un HTTP 403 conserve les KPI Vélib’ et
affiche « Météo indisponible » ; le code et l’explication sont dans « Détails ».
En cas d’erreur réseau, le dernier résultat visible est conservé.

Après mise à jour, redémarrer FastAPI pour exposer `/stats`, puis Expo avec
`node ./node_modules/expo/bin/cli start --lan --clear` depuis `frontend/`.

### Vérification du tableau de bord

Les tests Python incluent les calculs, les valeurs inconnues, les mesures
invalides, les groupes vides et le réessai du même relevé. Le test visuel utilise
un serveur **fictif et temporaire** séparé, sans écrire dans les données réelles :

```powershell
# Terminal 1, racine du projet (redémarrer ce serveur entre deux tests)
& '.\.venv\Scripts\python.exe' scripts/dashboard_fixture.py
# Terminal 2, dossier frontend
node ./node_modules/expo/bin/cli start --localhost --port 8082
# Terminal 3, dossier frontend
$env:TEST_APP_API_URL = 'http://192.168.1.22:8000' # même valeur que .env.local
node ./scripts/check-dashboard.cjs
```

Chrome installé est requis. Le test intercepte les appels vers cette adresse et
les envoie uniquement au backend temporaire `127.0.0.1:8001`. Il vérifie l’accueil,
les onglets, les swipes dans les deux sens, le déplacement de Leaflet, le scroll
vertical, le 403 puis le réessai réussi, les groupes vides, la mise à jour des deux
pages après collecte et la conservation des KPI lors d’une coupure réseau.
Les captures de test sont dans `outputs/validation_dashboard/` et portent le
suffixe `TEST`. Le rendu 360 × 740 est testé dans Chrome avec émulation mobile ;
les gestes natifs, les zones sûres et le bouton Retour restent à confirmer dans
Expo Go sur téléphone physique.

Deux programmes locaux : FastAPI sur le PC et Expo Go sur le téléphone. Les CSV, la clé Météo-France et les logs restent côté Python. Les commandes historiques sont conservées. Aucune opération Git/GitHub n’est nécessaire.

## Démarrage Windows / PowerShell

Prérequis : Python 3.12 dans `.venv`, Node.js 22.13 ou supérieur (22.17 vérifié), Expo Go compatible **SDK 58** sur Android/iPhone. La WebView utilisée est incluse dans Expo Go : aucune compilation native n’est nécessaire. Documentation : https://docs.expo.dev/versions/latest/sdk/webview/ et https://expo.dev/go.

### 1. Installer les dépendances, depuis la racine du projet

```powershell
& '.\.venv\Scripts\python.exe' -m pip install -r requirements.txt
& '.\.venv\Scripts\python.exe' -m pip check
Push-Location '.\frontend'
npm.cmd ci
Pop-Location
```

Les bibliothèques Leaflet sont déjà dans `backend/static/vendor/`, avec leurs licences. Pour les retélécharger seulement si ces fichiers manquent :

```powershell
& '.\.venv\Scripts\python.exe' scripts/preparer_carte.py
```

### 2. Premier terminal : clé et backend

Ouvrir `meteo_secret.py`, à côté de `main.py`, et remplacer uniquement
`COLLE_TA_NOUVELLE_CLE_ICI` par la clé, entre les guillemets. Enregistrer le fichier.
Cette configuration locale est réutilisée à chaque démarrage ; aucune saisie PowerShell n’est nécessaire.

```powershell
& '.\.venv\Scripts\python.exe' -m uvicorn backend.app:app --host 0.0.0.0 --port 8000
```

Garder ce terminal ouvert. La variable d’environnement `METEOFRANCE_API_KEY`, si elle contient une
clé, reste prioritaire sur le fichier. Les valeurs vides et `COLLE_TA_NOUVELLE_CLE_ICI` sont traitées
comme absentes. Pour utiliser le fichier à la place d’une ancienne variable dans ce terminal :
`Remove-Item Env:METEOFRANCE_API_KEY -ErrorAction SilentlyContinue`.
Après modification de `meteo_secret.py`, arrêter FastAPI avec Ctrl+C et le relancer.
Ne jamais mettre cette clé dans le frontend, `.env.local`, un CSV ou le chat.
Le cache de CSV météo réels reste utilisable sans aucune clé.

Utiliser un seul processus Uvicorn, sans `--workers` ni `--reload` : le gestionnaire des travaux conserve son verrou et les clés d’idempotence en mémoire. Les snapshots, CSV enrichis et métadonnées terminales sont persistants ; les identifiants de travaux en cours ne survivent pas au redémarrage.

Si Paquet Observations renvoie **401 ou 403**, le statut exact figure dans `weather_http_status` et dans le message mobile. Sur le portail Météo-France, vérifier que l’application est abonnée à **Paquet Observations v2**, que la clé est celle de cette application et qu’elle est encore valide. Une autorisation pour l’API Observations par station ne garantit pas celle du service Paquet.

### 3. Deuxième terminal : trouver l’IP et configurer Expo

Depuis la racine :

```powershell
Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway } |
    Select-Object InterfaceAlias, IPv4Address
Get-NetIPAddress -InterfaceAlias 'Wi-Fi' -AddressFamily IPv4 |
    Select-Object IPAddress

$ipPC = (Get-NetIPAddress -InterfaceAlias 'Wi-Fi' -AddressFamily IPv4 |
    Where-Object { $_.IPAddress -notlike '169.254.*' } |
    Select-Object -First 1).IPAddress
if (-not $ipPC) { throw 'Choisir l’adresse de la carte réseau réellement connectée au téléphone.' }
"EXPO_PUBLIC_API_URL=http://${ipPC}:8000" |
    Set-Content '.\frontend\.env.local' -Encoding ascii
```

Si le PC utilise Ethernet, choisir son adresse à la place de celle du Wi-Fi. Éviter les adresses VMware, VPN, WSL et `127.0.0.1`. Lors de l’implémentation, l’interface Wi-Fi avait l’adresse **10.25.166.185** ; elle peut changer. Le fichier public `.env.local` contient seulement cette adresse, jamais la clé météo. `localhost` sur le téléphone désigne le téléphone.

### 4. Même réseau

Connecter le PC et le téléphone au même Wi-Fi, sans isolation des clients. Un réseau invité, universitaire ou un VPN peut empêcher leur communication même si les noms des réseaux semblent corrects.

### 5. Lancer Expo et scanner

```powershell
Push-Location '.\frontend'
$env:REACT_NATIVE_PACKAGER_HOSTNAME = $ipPC
node '.\node_modules\expo\bin\cli' start --lan --port 8081
```

Laisser ce deuxième terminal ouvert. Scanner le QR code avec Expo Go sur Android ; sur iPhone, utiliser l’appareil photo puis ouvrir dans Expo Go. L’adresse de développement est `exp://IP_DU_PC:8081` (par exemple `exp://10.25.166.185:8081`). Si l’IP ou `.env.local` change, arrêter Expo et le relancer avec `--clear`.

Le lancement direct avec `node` contourne les erreurs de certains lanceurs `npx.cmd` dans ce dossier Windows dont le chemin contient `&`. Les scripts `npm.cmd run typecheck` et `npm.cmd run check-expo` utilisent également ce lancement direct.

### 6. Vérifier depuis le téléphone

1. Ouvrir `http://IP_DU_PC:8000/health` dans son navigateur : réponse JSON avec `status: ok`.
2. Dans Expo Go, choisir « Vérifier la connexion / charger le dernier résultat ».
3. Appuyer une fois sur « Nouveau snapshot » : collecte, puis enrichissement. Le bouton est désactivé pendant l’opération ; l’API dédoublonne aussi les demandes concurrentes et les réessais avec une même clé d’idempotence.
4. Activer « Météo » pour les postes nationaux. Les popups indiquent identifiant, heure et mesures disponibles.
5. Activer « Vélib’ », puis « Grand Paris » pour zoomer sur les bornes. Le regroupement des marqueurs se défait au zoom ; les bornes sans météo restent visibles.
6. Vérifier la date des données visibles et les compteurs. Rouge = **Station vide dans ce snapshot**. « Passage à zéro » reste réservé à `alert` sur deux relevés.
7. Si la météo n’est pas encore publiée, utiliser « Réessayer la météo du même relevé ». Le CSV enrichi du même snapshot est mis à jour et la carte se recharge, sans nouvelle collecte Vélib’.

Un échec de collecte conserve le dernier résultat réussi. Une collecte Vélib’ réussie sans météo produit un état `meteo_indisponible` et reste consultable. La météo est une **observation du poste voisin**, pas une mesure effectuée sur la borne ni une prévision.

## Si le téléphone n’accède pas au backend

Vérifier `/health` d’abord sur le PC (`http://127.0.0.1:8000/health`), puis sur le téléphone avec l’IP du PC. Vérifier que Python écoute sur `0.0.0.0`, l’IP réseau, le Wi-Fi et le VPN. Si le PC répond mais pas le téléphone, autoriser Python et Node sur le réseau privé dans le pare-feu Windows.

Si nécessaire, dans un PowerShell administrateur, après avoir vérifié que le réseau utilisé est bien privé :

```powershell
Get-NetConnectionProfile
New-NetFirewallRule -DisplayName 'Alerte Velib Python local' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8000 -Profile Private -RemoteAddress LocalSubnet
New-NetFirewallRule -DisplayName 'Alerte Velib Expo local' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8081 -Profile Private -RemoteAddress LocalSubnet
```

L’application locale n’a pas d’authentification utilisateur : l’utiliser sur le réseau local de confiance. Aucun port ne doit être publié sur Internet pour cette démonstration. Ne pas désactiver globalement le pare-feu.

## CSV météo réel déjà téléchargé : sans clé

Déposer les **paquets nationaux réels** dans `data/meteo/national/` (nom libre). Séparateur `;`, UTF-8 ; colonnes `geo_id_insee`, `lat`, `lon`, `validity_time`, et mesures facultatives `t`, `u`, `ff`, `rr1`. Les dates doivent comporter un fuseau. Le programme réutilise le fichier le plus récemment modifié contenant l’heure cible, sans concaténer différentes révisions d’un même paquet. Un fichier d’une autre heure n’est pas utilisé. Ne pas déposer les fixtures de test dans ce dossier.

Le backend consulte ces fichiers à chaque réessai, même sans clé et même pour un ancien snapshot. Un autre dossier peut être choisi avant de lancer Python : `$env:METEOFRANCE_CSV_DIR = 'D:\chemin\paquets_reels'`.

La CLI utilise exactement le même service :

```powershell
# Nouveau snapshot puis paquet national et fusion
& '.\.venv\Scripts\python.exe' main.py enrichir
# Même snapshot à réenrichir ; remplacer par un nom existant
& '.\.venv\Scripts\python.exe' main.py enrichir 'data\snapshot_EXISTANT.csv' --rayon-km 10
# CSV national réel explicite, sans clé
& '.\.venv\Scripts\python.exe' main.py enrichir 'data\snapshot_EXISTANT.csv' --meteo-national 'data\meteo\national\export_postman.csv'
```

Retour CLI : 0 si terminé, 2 si météo indisponible, 1 si erreur. Les identifiants des snapshots enrichis commencent par `snapshot_` et restent dans `data/`.

## Données, jointure et fichiers

- `data/snapshot_*.csv` : relevés Vélib’ immuables, virgules, identifiants texte. `collected_at` est l’heure réelle UTC de collecte ; le nom correspond à l’écriture légèrement postérieure. `duedate` est l’heure source d’une borne.
- `data/meteo/national/national_HEURE_SUFFIXE.csv` : paquets météo réels séparés, sans clé. Le backend contrôle les `validity_time` et ne joint que l’heure cible.
- `outputs/enrichis/velib_meteo_HORODATAGE_SUFFIXE.csv` : un seul CSV fusionné par snapshot ; un réessai remplace atomiquement ce fichier, sans modifier le relevé Vélib’.
- `outputs/backend/snapshot_*.json` : métadonnées persistantes privées côté Python. Les chemins locaux de fichiers météo ne sont pas exposés par le schéma HTTP.
- `logs/backend.log` : opérations backend, comptes et erreurs génériques, sans clé ni corps de réponse météo. `logs/alertes.log` reste le journal de la CLI d’alerte.

Polars conserve une ligne par station Vélib’ et toutes les colonnes d’origine. `coordonnees_geo` donne `velib_lat`/`velib_lon`. Les heures sont normalisées en UTC ; `collected_at` est ramené au début de l’heure et comparé exactement à `validity_time`. Parmi les postes à cette heure, Haversine choisit le plus proche à une distance ≤ 10 km par défaut ; l’identifiant texte départage les égalités. Température : `t - 273.15` ; vent : `ff * 3.6`. Les valeurs manquantes restent vides.

Les champs météo incluent poste, coordonnées, distance, heure, `temperature_c`, `humidite_pct`, `vent_kmh`, `rr1_brut`, `precipitations_mm`, source et statut :

| Statut | Signification |
| --- | --- |
| `ok` | Poste associé ; certaines mesures peuvent manquer |
| `coordonnees_invalides` | Borne non géolocalisée, conservée dans le CSV |
| `aucune_observation_horaire` | Aucun poste géolocalisé à l’heure cible |
| `hors_rayon` | Les postes de la bonne heure sont tous trop loin |

Le sens du code `rr1=-0.1` n’étant pas établi par la documentation DPObs consultée, il reste dans `rr1_brut` ; les précipitations négatives ou inconnues sont affichées « non disponible ».

### Problème Paris Data diagnostiqué et corrigé

Le 3 décembre, l’export CSV **et l’export JSON** avaient 1 525 lignes avec noms et coordonnées vides. En revanche `/records` donnait bien ces champs. `collecte.py` détecte l’export entièrement sans positions et reprend le relevé complet via `/records`, pages de 100 triées par `stationcode`, avec contrôles de taille et d’unicité. Disponibilités et positions proviennent alors de ce même relevé paginé ; aucune coordonnée ancienne ou inventée n’est ajoutée. Le repli réel a récupéré **1 525 noms et 1 525 positions**.

La réponse brute inspectée et les Swagger téléchargés sont dans `outputs/diagnostic_velib/`. Si une future réponse reste sans coordonnées après repli, les bornes restent dans le CSV ; l’API et l’application signalent l’absence d’emplacements.

### Sources officielles vérifiées

- Paris Data : https://opendata.paris.fr/explore/dataset/velib-disponibilite-en-temps-reel/
- Swagger Paquet Observations **v2** : https://portail-api.meteofrance.fr/api/am/devportal/v3/apis/225b5f88-0df0-4b20-9261-74ded7beac54/swagger
- Endpoint national : `https://public-api.meteofrance.fr/public/DPPaquetObs/v2/paquet/stations/horaire`, paramètres **`date`**, **`format=csv`**, en-tête **`apikey`**. Ce n’est ni le paquet départemental `/paquet/horaire` ni l’API par station.
- Documentation métier : https://portail-api.meteofrance.fr/api/am/devportal/v3/apis/a4883033-e795-42e4-b300-b1714d5aaf98/documents/c6d3b800-10a4-4e88-a9b5-890eed13fe08/content — rétention 24 h, publication horaire généralement après l’heure ronde.
- Unités : https://donneespubliques.meteofrance.fr/client/document/descriptiftechnique_observations_donneespubliques_v2_20250315_403.pdf
- Plan IGN : https://openlayers.org/en/latest/examples/wmts-ign.html — WMTS Géoplateforme, couche `GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2`, matrice `PM`, attribution © IGN. La page est servie par Python en **HTTP**, jamais ouverte en `file://`. Les tuiles nécessitent Internet sur le téléphone.

## API et architecture

| Route | Rôle |
| --- | --- |
| `GET /health` | Connexion au backend |
| `POST /snapshots` | Créer un travail, réponse 202 ; JSON facultatif `{"rayon_km":10}` |
| `GET /jobs/{id}` | État du travail et identifiant du snapshot dès qu’il existe |
| `GET /snapshots/latest` | Dernier relevé réussi, même partiellement sans météo ; 404 avant toute collecte |
| `GET /snapshots/{id}` | Résumé, compteurs, messages et état météo |
| `POST /snapshots/{id}/enrich` | Réessayer le même relevé, réponse 202 |
| `GET /snapshots/{id}/layers` | Deux listes `meteo` et `velib`, positions valides seulement |
| `GET /snapshots/{id}/csv` | Télécharger le CSV fusionné complet |
| `GET /map/{id}` | Carte HTTP pour la WebView |
| `GET /map` | Fond de carte initial sur la France, sans observations |
| `GET /docs` | Documentation interactive FastAPI |

États : `collecte_en_cours`, `enrichissement_en_cours`, `termine`, `meteo_indisponible`, `erreur`.

`backend/routes.py` contient les routes, `backend/schemas.py` les réponses, `backend/jobs.py` la file unique, `services.py` le traitement partagé CLI/API. `meteo_national.py` gère Paquet Observations et son cache. Les modules précédents assurent collecte, lecture, fusion et alerte. `frontend/src/screens/MainScreen.tsx` contient l’écran, `components/ObservationMap.tsx` la WebView et `api/client.ts` le client HTTP. Leaflet est dans `backend/static/` et utilise le regroupement des marqueurs.

## Commandes historiques conservées

```powershell
& '.\.venv\Scripts\python.exe' main.py snapshot
& '.\.venv\Scripts\python.exe' main.py alert 'data\ANCIEN.csv' 'data\RECENT.csv'
& '.\.venv\Scripts\python.exe' main.py demo
& '.\.venv\Scripts\python.exe' main.py meteo --snapshot 'data\snapshot_EXISTANT.csv'
& '.\.venv\Scripts\python.exe' main.py carte 'data\snapshot_EXISTANT.csv' --meteo 'data\meteo' --rayon-km 10
```

`meteo` reste le téléchargement de trois postes par défaut (Montsouris, Le Bourget, Orly). `carte` reste l’export Folium historique `outputs/velib_meteo.csv` et `outputs/carte_velib_meteo.html`. L’application mobile utilise le paquet **national** et la nouvelle carte HTTP Plan IGN.

Pour L’Alerte : deux collectes espacées de quelques minutes, puis `alert` **du plus ancien au plus récent**. La comparaison par `stationcode` ne déclenche du rouge et un WARNING que pour strictement positif → zéro. Les nombres manquants et les stations absentes restent non comparables. Les anciens snapshots sont préservés.

## Tests et validation

```powershell
& '.\.venv\Scripts\python.exe' -m unittest discover -s tests -v
Push-Location '.\frontend'
node '.\node_modules\typescript\bin\tsc' --noEmit
node '.\node_modules\expo\bin\cli' install --check
Pop-Location
```

Les **36 tests Python** sont hors réseau : 20 tests antérieurs conservés, 10 tests backend/national et
6 tests de configuration de clé. Ils couvrent proximité et heures, égalités, rayon, lignes conservées,
absences de coordonnées, conversions, API, échecs sans perte du dernier résultat, réessai sans nouveau
relevé, idempotence, cache CSV national, erreurs 401/403/publication, repli Paris Data paginé,
priorité de l’environnement, fichier secret local et valeurs absentes. Ils ne constituent pas une validation météo réelle.

Résultat réellement obtenu pendant l’implémentation : `/health` HTTP 200, création HTTP 202 du
`snapshot_20261203T081513_439357Z_6d1ac6b4` (collecte 08:15:13.433122 UTC), **1 525 bornes
géolocalisées**, **0 poste météo reçu**, **0 borne enrichie**, **1 525 sans météo**. L’état est
`meteo_indisponible` / `cle_absente`, et le CSV fusionné contient bien toutes les lignes.
Le téléchargement météo réel et la vérification sur téléphone sont reportés à la demande de l’utilisateur.
Les bundles Android et iOS ont été compilés avec succès par Metro ; TypeScript et la vérification des
dépendances Expo passent. Le test navigateur a affiché les 1 525 bornes sans météo, avec des tuiles IGN
réellement chargées et sans erreur JavaScript. Les serveurs de vérification ont été arrêtés pour libérer les ports.

Pour la validation réelle, **une fois le backend lancé avec sa clé**, dans un autre terminal à la racine :

```powershell
# Nouveau snapshot Vélib’ + vrai paquet national
& '.\.venv\Scripts\python.exe' scripts/verifier_reel.py --nouveau
# Ou réessayer la météo du dernier relevé, sans nouvelle collecte
& '.\.venv\Scripts\python.exe' scripts/verifier_reel.py
```

Le rapport `outputs/validation_mobile/dernier_test_reel.json` donne heures, postes reçus, bornes associées/non associées et nombres de marqueurs. `validation_meteo_reelle=true` exige un paquet réel et un traitement terminé ; le code de sortie est 2 si la météo manque. Aucun jeu de démonstration n’est utilisé par le backend.

Un test navigateur supplémentaire (Chrome installé) vérifie la carte sur un écran 390 × 844, les compteurs de marqueurs, les interrupteurs, les popups et le chargement effectif des tuiles IGN :

```powershell
Push-Location '.\frontend'
$env:TEST_API_URL = 'http://127.0.0.1:8000'
node '.\scripts\check-map.cjs'
Pop-Location
```

Sa capture est `outputs/validation_mobile/carte_mobile.png`. Il ne remplace pas le test sur téléphone dans Expo Go. Le bundle Android a été compilé par Metro pendant les vérifications ; l’ouverture sur téléphone, les permissions réseau local d’iOS et la communication Wi-Fi restent à vérifier sur l’appareil.

L’audit npm initial signale trois alertes modérées transitives dans la chaîne Expo/fingerprint/minimatch. Le correctif automatique proposé rétrograde Expo à un SDK incompatible avec le choix actuel ; il n’a pas été appliqué de force.


## Diagnostic précis du HTTP 403 météo

`GET /health` indique `meteo_key_source` : uniquement `meteo_secret.py`,
`environnement METEOFRANCE_API_KEY` ou `aucune`. La valeur de la clé n’est jamais exposée.
La variable d’environnement reste prioritaire ; modifier le fichier ne remplace pas une ancienne
variable déjà chargée dans le processus. Après changement, relancer FastAPI.

Le test réel du 3 décembre sur `snapshot_20261203T091921_848463Z_31919a03`
(collecte 09:19:21.842827 UTC, observation cible 09:00 UTC) a renvoyé **HTTP 403, code 900908**.
La source utilisée était `meteo_secret.py`. Aucun paquet météo n’a été reçu :
1 525 bornes conservées, 0 poste, 0 borne enrichie. Ce résultat ne valide pas l’accès météo réel.
Les rapports sont dans `outputs/validation_mobile/diagnostic_meteo_403.json` et
`outputs/validation_mobile/dernier_test_reel.json`.

Le code 900908 signifie que la clé n’a pas les droits requis sur cette API, notamment quand elle
n’inclut pas le bon abonnement. Sources :
https://apim.docs.wso2.com/en/4.5.0/troubleshooting/error-handling/ et
https://confluence-meteofrance.atlassian.net/wiki/spaces/OpenDataMeteoFrance/pages/1447788546/.
L’autorisation pour **Données publiques d’observation / DPObs v2** est distincte de celle de
**Paquet Observations / DPPaquetObs v2**.

Pour corriger l’accès sur le portail :

1. Se connecter à https://portail-api.meteofrance.fr/.
2. Ouvrir le catalogue **Paquet Observations**, sélectionner **v2**, puis **Souscrire à l’API gratuitement**.
3. Choisir la même application que celle qui génère la clé utilisée par le projet.
4. Dans les abonnements de cette application, vérifier que **DonneesPubliquesPaquetObservation v2** est actif.
5. Générer/régénérer une **clé API de production après cette souscription** pour qu’elle couvre cet abonnement.
   Utiliser une clé API pour l’en-tête `apikey`, pas un jeton temporaire prévu pour `Authorization: Bearer`.
6. Coller cette nouvelle clé uniquement dans `meteo_secret.py`, entre les guillemets, et enregistrer.
   Ne pas faire de remplacement global dans les fichiers du projet.
7. Dans le terminal du backend, après Ctrl+C, supprimer une éventuelle ancienne variable, puis relancer :

```powershell
Remove-Item Env:METEOFRANCE_API_KEY -ErrorAction SilentlyContinue
& '.\.venv\Scripts\python.exe' -m uvicorn backend.app:app --host 0.0.0.0 --port 8000
```

La suppression de la variable est utile seulement pour choisir explicitement la clé du fichier local.
Le projet continue de prendre en charge les clés définies volontairement dans l’environnement.

Depuis le téléphone, appuyer sur **Réessayer la météo du même relevé**, ou, dans un autre terminal :

```powershell
& '.\.venv\Scripts\python.exe' scripts/verifier_reel.py --snapshot 'snapshot_20261203T091921_848463Z_31919a03'
```

Cette commande appelle exactement `POST /snapshots/ID/enrich`, conserve le snapshot Vélib’ et le rayon
de 10 km et vérifie aussi `GET /snapshots/ID/layers`. Le succès réel exige des observations et des
postes dans cette couche, pas seulement un serveur joignable. Si 403/900908 persiste après nouvelle
clé et abonnement actif, contacter le support du portail avec l’API et sa version, le code et l’heure
UTC de la requête ; ne pas transmettre la clé dans un message ou un journal.
