"""Source modifiable du rapport. Python 3.12 + reportlab.
Exécution depuis la racine : .venv/Scripts/python.exe docs/generer_rapport.py
Les outils temporaires de cette session sont dans tmp/pdfs/lib.
Aucun fichier de l'application n'est modifié et aucune clé n'est lue.
"""
from pathlib import Path
import csv, json, sys, shutil, hashlib
from datetime import datetime, timezone, timedelta
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tmp/pdfs/lib'))
sys.path.insert(0, str(ROOT))
from statistiques import calculer_statistiques
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.graphics.shapes import Drawing, Rect, Line, Polygon, String

OUT = ROOT / 'docs'; OUT.mkdir(exist_ok=True)
ASSETS = OUT / 'rapport_assets'; ASSETS.mkdir(exist_ok=True)
for name in ['meteo_reelle_detail.png', 'capacite_reelle_1525.png']:
    source = ROOT / 'outputs/validation_dashboard' / name
    if source.exists(): shutil.copy2(source, ASSETS / name)

metas = [json.loads(p.read_text(encoding='utf-8')) for p in (ROOT / 'outputs/backend').glob('snapshot_*.json')]
meta = max((m for m in metas if m['state'] in ('termine', 'meteo_indisponible')), key=lambda m: m['collected_at'])
sid = meta['id']
raw = ROOT / 'data' / (sid + '.csv')
enriched = ROOT / 'outputs/enrichis' / ('velib_meteo_' + sid.removeprefix('snapshot_') + '.csv')
with enriched.open(encoding='utf-8-sig', newline='') as f:
    rows = list(csv.DictReader(f))
stats = calculer_statistiques(rows)
date_local = datetime.fromisoformat(meta['collected_at']).astimezone(timezone(timedelta(hours=1))).strftime('%d/%m/%Y à %H:%M:%S')  # CET en décembre.
audit = {'date_rapport':'2026-12-03', 'snapshot':sid, 'collected_at':meta['collected_at'], 'enriched_at':meta['enriched_at'],
         'state':meta['state'], 'weather_scope':meta.get('weather_scope'), 'weather_count':meta['weather_count'],
         'station_count':stats['station_count'], 'known':stats['known_availability_count'], 'bikes':stats['available_bikes'],
         'empty':stats['empty_count'], 'empty_pct':stats['empty_share_pct'], 'matched':stats['weather_matched_count'],
         'capacity_points':len(stats['capacity_points']), 'temperature_points':len(stats['temperature_points']),
         'weather_stations_in_chart':stats['temperature_weather_station_count'], 'rain_groups':stats['rain_groups'],
         'raw_sha256':hashlib.sha256(raw.read_bytes()).hexdigest(),
         'sources':[str(raw.relative_to(ROOT)), str(enriched.relative_to(ROOT)), f'outputs/backend/{sid}.json', 'logs/backend.log'],
         'tests_session':{'python':'48 tests, OK', 'typescript':'exit 0', 'eslint':'exit 0', 'navigation':'9 cas, OK'},
         'note':'Aucune nouvelle collecte ni appel Météo-France pendant la rédaction. Résultats réels persistés et recalculés.'}
(OUT / 'rapport_donnees_verifiees.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding='utf-8')

for name, file in [('Body','arial.ttf'), ('Bold','arialbd.ttf'), ('Italic','ariali.ttf'), ('Mono','consola.ttf')]:
    pdfmetrics.registerFont(TTFont(name, str(Path('C:/Windows/Fonts') / file)))
pdfmetrics.registerFontFamily('Body', normal='Body', bold='Bold', italic='Italic', boldItalic='Bold')
TEAL = colors.HexColor('#087c86'); DARK = colors.HexColor('#123b42'); GREY = colors.HexColor('#45636a')
PALE = colors.HexColor('#eef5f3'); ORANGE = colors.HexColor('#9a5919')
styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name='B', fontName='Body', fontSize=10.1, leading=15, textColor=DARK, spaceAfter=9))
styles.add(ParagraphStyle(name='SmallB', parent=styles['B'], fontSize=8.3, leading=11.4, spaceAfter=5))
styles.add(ParagraphStyle(name='H1B', fontName='Bold', fontSize=24, leading=29, textColor=DARK, spaceAfter=18))
styles.add(ParagraphStyle(name='H2B', fontName='Bold', fontSize=13.2, leading=18, textColor=TEAL, spaceBefore=9, spaceAfter=7))
styles.add(ParagraphStyle(name='CodeB', fontName='Mono', fontSize=8.1, leading=12, backColor=PALE, borderPadding=8, spaceBefore=6, spaceAfter=14))
styles.add(ParagraphStyle(name='CellB', parent=styles['B'], fontSize=8.1, leading=11.1, spaceAfter=0))
styles.add(ParagraphStyle(name='CapB', parent=styles['B'], fontSize=8.4, leading=12, textColor=GREY, spaceAfter=12))
story=[]
def p(t, style='B'): return Paragraph(t, styles[style])
def add(t, style='B'): story.append(p(t,style))
def h(t): add(t,'H2B')
def code(t): add(escape(t).replace('\n','<br/>').replace('  ','&nbsp;&nbsp;'),'CodeB')
def table(head, data, widths=None):
    content = [[p('<b>'+escape(str(c))+'</b>', 'CellB') for c in head]]
    content += [[p(escape(str(c)).replace('\n','<br/>'),'CellB') for c in row] for row in data]
    t=Table(content, colWidths=widths, repeatRows=1, hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),PALE),('VALIGN',(0,0),(-1,-1),'TOP'),
        ('LEFTPADDING',(0,0),(-1,-1),7),('RIGHTPADDING',(0,0),(-1,-1),7),('TOPPADDING',(0,0),(-1,-1),7),
        ('BOTTOMPADDING',(0,0),(-1,-1),7),('LINEBELOW',(0,0),(-1,0),1,TEAL),
        ('LINEBELOW',(0,1),(-1,-1),.3,colors.HexColor('#dce5e2'))]))
    story.append(t); story.append(Spacer(1,10))
sections=[('synthese','1. Objet et parcours utilisateur'),('architecture','2. Architecture et responsabilités'),
 ('sequence','3. Du bouton au résultat'),('dashboard','4. Tableau de bord et graphiques'),('cleaning','5. Collecte et qualité des données'),
 ('alerte','6. Mission « L’Alerte »'),('jointure','7. Enrichissement Vélib’ + météo'),('schema','8. CSV fusionné et contrat HTTP'),
 ('reperage1','9. Repérage dans le code - données'),('reperage2','10. Repérage dans le code - interface'),
 ('lancement','11. Installation et lancement Windows'),('resultats','12. Résultats réels vérifiés'),
 ('tests','13. Tests, preuves et limites'),('sources','14. Sources et reproduction du rapport')]
def page(key,title):
    story.append(PageBreak()); add(f'<a name="{key}"/>{title}','H1B')
def diagram_box(d,x,y,w,hh,title,lines=()):
    d.add(Rect(x,y,w,hh,rx=9,ry=9,fillColor=PALE,strokeColor=TEAL,strokeWidth=.7))
    d.add(String(x+w/2,y+hh-20,title,fontName='Bold',fontSize=11,textAnchor='middle',fillColor=DARK))
    for i,line in enumerate(lines): d.add(String(x+w/2,y+hh-38-i*14,line,fontName='Body',fontSize=9,textAnchor='middle',fillColor=GREY))
def arrow(d,x1,y1,x2,y2,label=''):
    d.add(Line(x1,y1,x2,y2,strokeColor=TEAL,strokeWidth=1.3))
    import math
    a=math.atan2(y2-y1,x2-x1); l=7
    d.add(Polygon([x2,y2,x2-l*math.cos(a-.45),y2-l*math.sin(a-.45),x2-l*math.cos(a+.45),y2-l*math.sin(a+.45)],fillColor=TEAL,strokeColor=TEAL))
    if label:d.add(String((x1+x2)/2+5,(y1+y2)/2+5,label,fontName='Body',fontSize=8,fillColor=GREY))

# 1 - Garde
story.append(Spacer(1,70)); add('PYTHON &amp; SCRIPTING','H2B')
add('L’Alerte Vélib’','H1B'); add('Rapport technique et fonctionnel','H2B')
add('Une application mobile pour observer la disponibilité des vélos, détecter les passages à zéro et rapprocher les stations des observations météo réelles.')
story.append(Spacer(1,30))
table(['Périmètre','État du projet examiné'],[
 ('Interface','React Native, TypeScript, Expo Go SDK 58 ; Carte et Tableau de bord'),
 ('Traitements','Python, FastAPI, Polars, CSV et journalisation'),
 ('Météo vérifiée','Observations réelles sur trois postes locaux ; paquet national refusé en 403'),
 ('Date de référence','3 décembre 2026 - fuseau Europe/Paris')],[115,390])
story.append(Spacer(1,35)); add('Document établi à partir du code actuel, des fichiers persistés, des journaux et de tests relancés pendant cette session. Les preuves historiques et les validations encore nécessaires sont distinguées explicitement.','CapB')
add('Aucune opération Git/GitHub. Aucun secret reproduit. Aucun code applicatif modifié pour ce rapport.','CapB')

# 2 - Sommaire cliquable
page('sommaire','Sommaire')
for i,(key,title) in enumerate(sections,3): add(f'<link href="#{key}" color="#087c86">{title}</link> <font color="#45636a"> · {i}</font>')
h('Comment lire le rapport')
add('<b>Implémenté</b> : repéré dans les fichiers actuels. <b>Recalculé</b> : résultat reconstruit à partir du CSV enregistré. <b>Trace historique</b> : capture ou journal déjà disponible. <b>À valider</b> : point non confirmé sur téléphone dans cette rédaction.')
add('Les numéros du sommaire correspondent aux pages du PDF ; chaque entrée ouvre directement sa section. Les chemins cités sont relatifs à la racine du dossier ouvert dans VS Code.','CapB')

page(*sections[0])
add('L’application poursuit deux objectifs distincts : constater l’état des stations dans un relevé et détecter, via la CLI, celles qui passent d’un nombre positif de vélos à zéro entre deux relevés. La météo enrichit les observations ; elle ne commande pas le déclenchement de l’alerte.')
h('Depuis le téléphone')
add('La page d’accueil est <b>Carte</b>. Deux interrupteurs affichent les stations Vélib’ et les postes météo. Les marqueurs sont regroupés par Leaflet ; le zoom dissocie les groupes. Au toucher, une station indique son nom, son code, le nombre de vélos, l’heure du relevé et, si elle existe, l’observation du poste voisin avec sa distance. Le rouge signifie « Station vide dans ce snapshot ».')
add('Le bouton <b>Nouveau snapshot</b> lance une collecte puis un enrichissement. Il devient indisponible pendant le travail. L’état court distingue collecte, enrichissement, absence de météo et erreur de connexion ; les détails techniques et l’action utile sont regroupés dans un panneau ouvrable.')
h('Navigation et continuité')
add('Les onglets <b>Carte</b> et <b>Tableau de bord</b> sont présents en bas. Un swipe à gauche depuis la carte ouvre les chiffres ; un swipe à droite revient à la carte. Les zones de swipe excluent la WebView pour préserver les gestes Leaflet. Le fournisseur SnapshotProvider reste monté et partage le relevé et ses statistiques ; une navigation ne crée pas de snapshot.')
h('Parcours complet illustré par le code')
add('1. Ouvrir Expo Go sur le même réseau que le PC.<br/>2. Appuyer une fois sur Nouveau snapshot.<br/>3. Suivre la collecte puis la récupération météo.<br/>4. Consulter les marqueurs du résultat sur la carte.<br/>5. Passer au tableau de bord et toucher un point.<br/>6. Si la météo manque, réessayer celle du même relevé, sans nouvelle collecte Vélib’.')
add('Ce parcours est implémenté et couvert en partie par les tests. Les captures téléphone fournies dans la conversation confirment l’ouverture du tableau de bord ; elles ne constituent pas une recette exhaustive de tous les gestes natifs.','CapB')

page(*sections[1])
add('Le téléphone exécute l’interface et affiche la carte. Le PC conserve les données et le secret, exécute les traitements et sert l’API ainsi que les fichiers Leaflet. Les sources externes sont consultées côté Python, sauf les tuiles IGN chargées par la carte.')
d=Drawing(505,330)
diagram_box(d,5,220,150,95,'Téléphone',('Expo Go / TypeScript','Écrans + état partagé','WebView Leaflet'))
diagram_box(d,210,220,165,95,'Backend FastAPI',('Routes JSON + HTML','Travaux / service','Collecte + Polars'))
diagram_box(d,210,70,165,105,'Fichiers sur le PC',('Snapshots et CSV enrichis','Cache météo / manifestes','Logs INFO et WARNING'))
diagram_box(d,5,30,150,85,'Fond IGN',('Tuiles WMTS','Internet depuis la carte'))
diagram_box(d,395,150,105,145,'Sources externes',('Paris Data','Météo-France','Paquet national','ou postes locaux'))
arrow(d,155,280,210,280,'HTTP');arrow(d,210,245,155,245,'JSON');arrow(d,290,220,290,175,'CSV');arrow(d,375,265,395,265);arrow(d,395,205,375,205);arrow(d,75,220,75,115,'WMTS')
story.append(d); add('Figure 1. Architecture actuelle. Les flèches représentent les flux principaux ; aucune clé météo ne transite vers le téléphone.','CapB')
table(['Couche','Implémentation'],[
 ('Mobile','frontend/src/app/_layout.tsx ; screens/ ; components/ ; state/SnapshotContext.tsx'),
 ('API et tâches','backend/app.py ; backend/routes.py ; backend/jobs.py'),
 ('Métier partagé','services.py ; collecte.py ; meteo_national.py ; carte.py ; statistiques.py'),
 ('Carte mobile','backend/static/map.html + map.js ; bibliothèques locales static/vendor/')],[105,400])

page(*sections[2])
d=Drawing(505,385)
steps=[('1. Action du téléphone','POST /snapshots + Idempotency-Key'),('2. Travail accepté','202 : identifiant du job ; GET /jobs/{id}'),('3. Collecte réelle','Paris Data vers data/snapshot_*.csv'),('4. Observations météo','Cache, paquet national ou postes locaux'),('5. Jointure et sauvegarde','Polars ; CSV enrichi + manifeste atomiques'),('6. Retour dans les deux pages','Snapshot + /stats ; carte HTML puis /layers')]
for i,(title,line) in enumerate(steps):
    y=325-i*62;diagram_box(d,40,y,425,52,title,(line,))
    if i<5:arrow(d,250,y,250,y-10)
story.append(d);add('Figure 2. Séquence d’un nouveau snapshot. Le suivi du job est distinct du téléchargement des données finales.','CapB')
h('Traitement en arrière-plan et reprise')
add('Travaux utilise un ThreadPoolExecutor avec un seul worker et un verrou. Les demandes concurrentes rejoignent le travail actif ; une même clé d’idempotence retrouve le même job. Le frontend interroge le job toutes les 1,5 seconde. Les identifiants de jobs et les clés d’idempotence sont en mémoire : ils ne survivent pas au redémarrage du backend.')
add('Les états sont collecte_en_cours, enrichissement_en_cours, termine, meteo_indisponible et erreur. Un échec conserve le dernier résultat réussi. Le réessai POST /snapshots/{id}/enrich saute la collecte Vélib’ et remplace l’enrichissement du même relevé.')

page(*sections[3])
table(['Indicateur','Définition et dénominateur'],[
 ('Disponibilité connue','Nombre de stations avec un nombre entier de vélos connu, fini et positif ou nul.'),
 ('Vélos disponibles','Somme sur les disponibilités connues ; null si aucune n’est connue.'),
 ('Stations vides','Nombre de stations à zéro ; pourcentage = vides / disponibilités connues × 100.'),
 ('Couverture météo','Stations avec meteo_statut=ok / toutes les stations du snapshot, y compris sans coordonnées.')],[125,380])
table(['Graphique actuel','Axes, population et interaction'],[
 ('Capacité et vélos disponibles','Nuage : X = capacity (places), Y = numbikesavailable (vélos). Deux valeurs connues requises ; capacité nulle admise. Rouge à zéro ; toucher pour nom et valeurs.'),
 ('Température et disponibilité','Nuage : X = temperature_c (°C), Y = vélos/capacité × 100 (%). Capacité > 0, disponibilité connue, température finie, poste associé et absence de démonstration. Compte des postes distincts.'),
 ('Pluie et stations vides','Barres : part vide par groupe pluie > 0 mm ou pluie = 0 mm. Disponibilité et pluie valides requises ; effectif de chaque groupe affiché.'),
 ('Disponibilité moyenne par température','Barres : vélos moyens par station dans les classes <5, [5,10[, [10,15[, [15,20[, ≥20 °C ; effectifs et unités affichés.')],[130,375])
add('Les graphiques sont descriptifs. Plusieurs stations peuvent partager une mesure météo : le nombre de points n’est pas le nombre d’observations indépendantes. Les groupes vides affichent « Données insuffisantes ». Les taux supérieurs à 100 % ne sont pas écrêtés : ce sont des incohérences possibles de la source, pas des valeurs corrigées artificiellement.')
add('Les nuages SVG utilisent des points semi-transparents. « Explorer les stations » et « Station suivante » permettent aussi de consulter les stations superposées. Sans observation admissible, le graphique météo affiche « Graphique météo indisponible » ; le nuage de capacité fonctionne encore.','CapB')

page(*sections[4])
h('Collecte Vélib’ et sauvegarde')
add('collecte.collecter() télécharge l’export CSV Paris Data et conserve toutes les colonnes d’origine. Lorsque les coordonnées sont entièrement absentes, lire_records() reprend tout le relevé via /records, par pages de 100 triées par stationcode. La taille et l’unicité sont contrôlées ; aucune position ancienne n’est ajoutée. collected_at est l’heure UTC réelle de collecte ; duedate reste la date source de chaque borne.')
h('Nettoyage et validation')
table(['Règle','Fonction et comportement'],[
 ('Structure et identifiants','comparaison.lire_snapshot() / valider() : colonnes requises, CSV non tronqué, codes texte uniques et sans espaces de bord. Les zéros initiaux sont conservés.'),
 ('Noms et vélos','collecter() remplace explicitement un nom absent. valider() convertit les nombres de vélos en entiers non négatifs ; une cellule vide reste null.'),
 ('Dates et nombres météo','meteo.utc(), heure(), nombre(), _lire_texte() : fuseau obligatoire, normalisation UTC, virgule décimale, nombres non finis exclus ; null, NULL, mq et cellules vides reconnus.'),
 ('Doublons météo','meteo.lire_meteo() retire les copies identiques ; des mesures contradictoires pour un poste et une heure sont refusées.'),
 ('Coordonnées et pluie','carte.coordonnees() vérifie les plages latitude/longitude. rr1 négatif devient une précipitation inconnue, tout en restant conservé dans rr1_brut.')],[120,385])
h('Ce que le nettoyage ne fait pas')
add('Il ne remplit pas arbitrairement les données absentes par zéro, ne fabrique pas de capacité et n’invente pas d’observation météo. Les capacités et vélos invalides sont exclus des nuages. Les bornes sans météo ou sans coordonnées restent dans le CSV enrichi et dans les KPI qui ne nécessitent pas ces champs.')

page(*sections[5])
add('Un snapshot est un état horodaté des stations Vélib’, enregistré dans un CSV distinct. La mission L’Alerte compare deux états : l’ancien en premier argument, le récent en second. Elle ne s’appuie pas sur les couleurs d’une seule carte.')
code("& '.\\.venv\\Scripts\\python.exe' main.py alert `\n  'data\\ANCIEN.csv' 'data\\RECENT.csv'")
h('Jointure des deux relevés')
add('comparaison.comparer() prépare les colonnes avec les suffixes _avant et _apres, puis effectue une jointure complète sur <b>stationcode</b>, validée en 1:1. L’ordre des lignes n’est pas une clé. Les stations absentes d’un relevé et les disponibilités manquantes sont classées non comparables.')
code('Alerte si numbikesavailable_avant > 0\net numbikesavailable_apres == 0')
table(['Ancien','Récent','Interprétation'],[('3 vélos','0 vélo','Alerte : passage à zéro (exemple illustratif).'),('0 vélo','0 vélo','Station déjà vide : aucune nouvelle alerte.'),('Inconnu','0 vélo','Non comparable : aucune transition démontrée.')],[85,85,335])
h('Affichage, export et journal')
add('restitution.restituer() affiche un tableau Rich rouge « Stations nouvellement vides », exporte outputs/alertes_*.csv et émet un LOGGER.warning par station. configurer_logs() écrit logs/alertes.log avec des dates UTC. Les lignes non comparables sont affichées en jaune et journalisées au niveau INFO.')
add('Une trace réelle disponible indique 1 525 stations comparées, 20 alertes et 0 non comparable pour les collectes du 03/12/2026 à 07:40:47 UTC et 07:44:55 UTC. Elle provient de logs/alertes.log et de outputs/alertes_20261203T074522_113116Z_1e14e6f1.csv ; elle n’est pas confondue avec le relevé enrichi plus récent.')
add('surveillance.ps1 peut enchaîner des snapshots et leurs comparaisons toutes les cinq minutes. Il n’existe pas de route API dédiée à l’alerte, ni de notification push implémentée. main.py demo reste une démonstration explicitement fictive.','CapB')

page(*sections[6])
h('Deux clés temporelles, puis une proximité géographique')
add('carte.fusionner() convertit collected_at en UTC, puis calcule heure_cible_utc en ramenant minutes et secondes à zéro. Cette colonne est jointe à validity_time des observations météo. Exemple illustratif : 22 h 07 en France métropolitaine le 3 décembre correspond à 21 h 07 UTC, donc à l’observation de 21 h 00 UTC. Il ne faut pas joindre 22 h locale à 22 h UTC.')
add('coordonnees_geo est séparé en velib_lat et velib_lon ; les lat/lon des postes deviennent meteo_lat et meteo_lon. La latitude/longitude n’est pas une égalité de jointure : elle sert à calculer la distance de Haversine. Le rayon terrestre utilisé est 6 371,0088 km.')
add('Pour chaque borne et la même heure, le code garde le poste le plus proche à une distance ≤ 10 km par défaut. Le tri est déterministe par distance puis identifiant de poste. Une jointure gauche finale sur l’index technique _ligne conserve toutes les bornes, avec au plus une observation associée par ligne.')
table(['meteo_statut','Sens'],[('ok','Poste associé ; certaines mesures peuvent néanmoins être manquantes.'),('coordonnees_invalides','La station Vélib’ ne dispose pas de coordonnées valides.'),('aucune_observation_horaire','Aucun poste géolocalisé pour l’heure cible.'),('hors_rayon','Des observations existent à cette heure, mais aucun poste dans le rayon autorisé.')],[165,340])
h('Pourquoi le paquet national et le repli local diffèrent')
add('meteo_national.obtenir_national() cherche d’abord des CSV réels en cache, avec priorité au paquet complet. À défaut, il interroge DPPaquetObs/v2. Sur 403 / 900908, obtenir_postes() tente les trois identifiants historiques via DPObs/v2 : 75114001 (Montsouris), 95088001 (Le Bourget), 91027002 (Orly). Seules les données de l’heure exacte sont admises.')
add('Le paquet national demeure interdit avec la clé testée historiquement, tandis que le repli par station a réellement réussi. weather_scope=postes_locaux signale la couverture limitée ; le refus national reste lisible dans le message détaillé. Si le repli échoue aussi, les données Vélib’ sont conservées et l’état météo reste indisponible.')

page(*sections[7])
table(['Colonnes essentielles','Sens / transformation'],[
 ('stationcode, name, capacity, numbikesavailable','Identité, nom, capacité source et disponibilité ; valeurs manquantes conservées.'),
 ('collected_at, duedate, heure_cible_utc','Heure de collecte, date source de la borne, heure UTC utilisée pour la jointure.'),
 ('velib_lat, velib_lon','Coordonnées de la station Vélib’.'),
 ('meteo_station_id, meteo_station_nom, meteo_lat, meteo_lon','Poste voisin retenu ; identifiant et coordonnées météo.'),
 ('validity_time, distance_km, meteo_statut','Heure observée, distance calculée et statut d’association.'),
 ('temperature_c, humidite_pct, vent_kmh','t - 273,15 (K vers °C), u (%), ff × 3,6 (m/s vers km/h).'),
 ('rr1_brut, precipitations_mm, meteo_source, meteo_demonstration','Pluie brute, pluie non négative en mm, provenance et indicateur de démonstration.')],[210,295])
add('Le CSV enrichi a une ligne par station Vélib’. Un CSV météo a une ligne par poste et heure, pas par borne. Une même observation peut donc être répétée dans plusieurs lignes enrichies. Les réponses /layers ne contiennent que les bornes géolocalisées ; /stats lit le CSV complet pour ne pas sous-compter les KPI.')
h('Routes actuelles dans backend/routes.py')
table(['Méthode et route','Rôle'],[
 ('GET /health','Disponibilité et nom de la source de clé, jamais sa valeur.'),('POST /snapshots ; GET /jobs/{job_id}','Créer une collecte (202), puis lire son avancement.'),
 ('GET /snapshots/latest ; GET /snapshots/{snapshot_id}','Métadonnées du dernier résultat ou d’un relevé précis.'),('POST /snapshots/{snapshot_id}/enrich','Réessayer la météo du même relevé.'),
 ('GET /snapshots/{snapshot_id}/layers, /stats, /csv','Couches géographiques, statistiques et téléchargement CSV.'),('GET /map ; GET /map/{snapshot_id} ; /static/*','Page Leaflet initiale ou liée à un relevé, puis ressources statiques.')],[260,245])

mapping1=[
 ('Collecte / sauvegarde','CLI snapshot','main.py snapshot','collecte.py : collecter(), lire_records(), ecrire_csv()','API Paris Data → data/snapshot_*.csv'),
 ('Snapshot mobile','Bouton Nouveau snapshot','POST /snapshots ; GET /jobs/{job_id}','frontend/src/components/SnapshotActions.tsx : SnapshotActions ; frontend/src/state/SnapshotContext.tsx : run(), follow() ; backend/routes.py : creer(), travail() ; backend/jobs.py : Travaux','Job en mémoire ; CSV brut puis manifeste'),
 ('Météo nationale / locale','Collecte et réessai','POST /snapshots/{snapshot_id}/enrich','backend/routes.py : reenrichir() ; meteo_national.py : obtenir_national(), obtenir_postes() ; meteo.py : telecharger()','Cache national_*.csv / dpobs_postes_*.csv ; sous-dossier postes/'),
 ('Jointure et export','CLI enrichir / API','main.py enrichir [SNAPSHOT]','services.py : ServiceSnapshots.traiter(), csv_path(), ecrire_atomique() ; carte.py : fusionner()','CSV brut + météo → outputs/enrichis/velib_meteo_*.csv'),
 ('Alerte et WARNING','Terminal Rich','main.py alert ANCIEN RECENT','comparaison.py : lire_snapshot(), comparer() ; restitution.py : restituer(), configurer_logs()','Deux CSV → outputs/alertes_*.csv + logs/alertes.log'),
 ('Carte CLI historique','Fichier HTML Folium','main.py carte SNAPSHOT --meteo CSV','carte.py : generer(), creer_carte()','outputs/carte_velib_meteo.html et velib_meteo.csv')]
page(*sections[8]);add('Repérage de bout en bout. Les chemins frontend sont relatifs à la racine, pas au sous-dossier frontend. Les fonctions run() et follow() sont internes à useSnapshotState().','CapB')
table(['Fonctionnalité','Où','Route / commande','Fichier et fonction / composant','Données'],mapping1,[72,64,100,170,99])

mapping2=[
 ('Carte / couches / marqueurs','Page Carte ; toucher un marqueur','GET /map/{snapshot_id} ; GET /snapshots/{snapshot_id}/layers','frontend/src/screens/MainScreen.tsx : MainScreen ; frontend/src/components/ObservationMap.tsx : ObservationMap ; backend/routes.py : carte(), couches() ; backend/static/map.js : setLayers(), focusArea()','CSV géolocalisé, postes météo, tuiles IGN'),
 ('Onglets et swipe','Barre basse / zones hors carte','Routes / et /dashboard (frontend)','frontend/src/app/_layout.tsx : RootLayout ; frontend/src/components/SwipeArea.tsx : SwipeArea ; frontend/src/utils/pageSwipe.ts : swipeDestination()','SnapshotProvider partagé ; aucune nouvelle collecte'),
 ('KPI et barres pluie / température','Tableau de bord','GET /snapshots/{snapshot_id}/stats','frontend/src/screens/DashboardScreen.tsx : DashboardScreen, Kpi, Bar ; services.py : statistiques() ; statistiques.py : calculer_statistiques()','CSV enrichi complet → compteurs, rain_groups, temperature_bins'),
 ('Deux nuages de points','Section Graphiques ; toucher / explorer','Même route /stats','frontend/src/components/SnapshotGraphs.tsx : SnapshotGraphs ; frontend/src/components/ScatterPlot.tsx : ScatterPlot ; frontend/src/components/ScatterPoint.tsx et frontend/src/components/ScatterPoint.web.tsx : ScatterPoint ; statistiques.py : calculer_statistiques()','capacity_points, temperature_points et postes distincts'),
 ('Connexion et erreurs','État court et panneau Détails','GET /health ; GET /snapshots/latest','frontend/src/api/client.ts : request(), health(), latest() ; frontend/src/components/SnapshotActions.tsx : SnapshotActions ; scripts/demarrer_mobile.ps1','EXPO_PUBLIC_API_URL dans frontend/.env.local ; API timeout 15 s'),
 ('État partagé / actualisation','Deux pages, collecte et réessai','GET /snapshots/{snapshot_id} + /stats','frontend/src/state/SnapshotContext.tsx : SnapshotProvider, useSnapshotState(), commit(), refresh()','Snapshot + statistiques ; révision de carte et sélection des graphiques')]
page(*sections[9]);table(['Fonctionnalité','Où','Route / commande','Fichier et fonction / composant','Données'],mapping2,[72,64,100,170,99])
add('Les fichiers frontend/src/components/ObservationMap.web.tsx et ScatterPoint.web.tsx adaptent l’aperçu PC. Ils ne remplacent pas la WebView et les événements SVG natifs utilisés sur téléphone.','CapB')

page(*sections[10])
add('Depuis la racine du projet, dans PowerShell. Le Python attendu est 3.12 ; Node.js doit être compatible avec le SDK Expo 58 installé. Les chemins contenant & sont protégés par des guillemets. Les fichiers requirements.txt et frontend/package-lock.json fixent les dépendances.')
h('Installation initiale')
code("& '.\\.venv\\Scripts\\python.exe' -m pip install -r requirements.txt\nPush-Location '.\\frontend'\nnpm.cmd ci\nPop-Location")
add('Si .venv n’existe pas : créer d’abord l’environnement avec un Python 3.12 installé, puis réutiliser les commandes ci-dessus. L’installation complète n’a pas été répétée pour ce rapport ; les dépendances en place ont permis les vérifications listées page 15.','CapB')
h('Terminal 1 - FastAPI')
code("& '.\\.venv\\Scripts\\python.exe' -m uvicorn backend.app:app --host 0.0.0.0 --port 8000")
h('Terminal 2 - Expo Go, depuis la racine')
code("& '.\\scripts\\demarrer_mobile.ps1'")
add('Ce script choisit l’IPv4 de Wi-Fi, écrit EXPO_PUBLIC_API_URL dans frontend/.env.local, fixe l’adresse annoncée par Metro et lance Expo avec --go --lan --clear --port 8081. Le paramètre -Interface permet de choisir Ethernet. -VerifierSeulement contrôle les serveurs sans lancer Expo. Ne pas utiliser une adresse VMware, un localhost du téléphone ou un ancien QR code.')
h('Connexion et clé')
add('PC et téléphone doivent être sur le même Wi-Fi, sans isolation. Tester depuis le téléphone http://IP_DU_PC:8000/health puis http://IP_DU_PC:8081/status. Scanner le QR code dans Expo Go. Garder les deux terminaux ouverts ; Ctrl+C les arrête. Ne pas démarrer une seconde instance sur les mêmes ports (erreur Windows 10048).')
add('La clé reste dans meteo_secret.py côté backend ; sa valeur ne figure pas dans ce document. METEOFRANCE_API_KEY dans l’environnement est prioritaire. Après changement, redémarrer FastAPI. Le backend mobile et enrichir réutilisent cette configuration ; la commande CLI historique meteo attend encore la variable d’environnement. Un cache réel correspondant à l’heure peut être utilisé sans clé.')

page(*sections[11])
add(f'<b>Relevé de référence :</b> {date_local} (heure de Paris).<br/><font size="8">{escape(sid)}</font>')
table(['Mesure recalculée / vérifiée','Valeur'],[
 ('Stations dans le CSV enrichi',stats['station_count']),('Disponibilités connues',stats['known_availability_count']),
 ('Vélos disponibles',stats['available_bikes']),('Stations vides',stats['empty_count']),('Part vide parmi les disponibilités connues',f"{stats['empty_share_pct']:.2f} %"),
 ('Stations avec météo / sans météo',f"{stats['weather_matched_count']} / {stats['station_count']-stats['weather_matched_count']}"),('Postes météo réels / portée',f"{meta['weather_count']} / {meta.get('weather_scope')}"),
 ('Points capacité / points température',f"{len(stats['capacity_points'])} / {len(stats['temperature_points'])}")],[300,205])
add(f"Sources primaires : outputs/backend/{escape(sid)}.json ; {escape(str(enriched.relative_to(ROOT)).replace(chr(92),'/'))}. Le script du rapport recalcule les KPI sur le CSV plutôt que de reprendre un chiffre de la conversation.",'CapB')
h('Météo réelle : preuve et portée')
add('logs/backend.log contient les enrichissements réussis avec trois postes et 1 420/1 525 bornes associées à 22:25:10 puis 22:33:56 le 3 décembre. Les CSV météo persistés et les métadonnées montrent le repli DPObs autorisé ; le message conserve le refus du paquet national. Il ne s’agit pas d’une validation de l’accès national complet.')
add('Les observations disponibles sont des mesures du poste voisin à l’heure UTC du relevé, pas des mesures sur chaque borne et pas des prévisions. Le rayon de 10 km explique une partie des stations sans météo. Les effectifs de points température diffèrent de la couverture lorsqu’une capacité n’est pas positive ou qu’une mesure nécessaire manque.')
h('Résultats descriptifs et non causaux')
for g in stats['rain_groups']:
    value='données insuffisantes' if g['empty_share_pct'] is None else f"{g['empty_share_pct']:.2f} % de stations vides"
    add(f"{escape(g['label'])} : {g['station_count']} stations admissibles ; {value}.")
add('Ces résultats sont ceux du relevé enregistré. Aucun nouveau téléchargement Météo-France ni nouveau snapshot n’a été déclenché pendant la rédaction. Ils ne prouvent pas la disponibilité actuelle du service à une autre heure.','CapB')

page(*sections[12])
table(['Vérification','Résultat / portée'],[
 ('Relancé pendant cette rédaction','python -m unittest discover -s tests -v : 48 tests, OK. Les tests utilisent des données et appels simulés, pas une collecte météo réelle.'),
 ('Relancé pendant cette rédaction','TypeScript tsc --noEmit : code 0 ; ESLint : code 0 ; check-navigation.cjs : 9 cas réussis.'),
 ('Recalcul sur fichiers réels','CSV enrichi, métadonnées et logs relus ; KPI et populations des nuages recalculés ; aucun relevé modifié.'),
 ('Traces de vérifications antérieures','Captures 360 × 740, sorties de validation météo et bundle outputs/scatter_android/metadata.json. Le bundle n’a pas été recompilé pendant cette rédaction.'),
 ('Téléphone physique','Captures partagées par l’utilisateur : tableau de bord et messages visibles. Aucune automatisation native ni recette complète dans cette session de rapport.'),
 ('À confirmer en démonstration','Gestes natifs, zones sûres, bouton Retour, reconnexion sur le Wi-Fi de la salle et actualisation des deux pages après une collecte réelle.')],[155,350])
add('Couverture des tests : comparaison et données absentes ; formats et doublons ; jointure temporelle/géographique et rayon ; conversions ; API et idempotence ; maintien du dernier résultat ; clés sans fuite ; refus 403 et repli ; KPI, groupes vides et populations des nuages. Le message « Échec : Délai dépassé » imprimé par un test de panne réseau est attendu ; le bilan global reste OK.')
h('Limites à présenter au professeur')
add('La météo actuelle couvre trois postes locaux, pas tous les postes nationaux. Les données sont horaires et leur publication peut être différée ; l’API conserve environ 24 h, tandis que le cache réel peut conserver les relevés déjà récupérés. Les données sources peuvent contenir des incohérences, notamment des vélos supérieurs à la capacité.')
add('Les travaux sont en mémoire, sans file persistante ni authentification utilisateur. L’application doit rester sur un réseau de confiance ; ce rapport ne valide pas un déploiement public. L’alerte de passage à zéro est une commande CLI et n’est pas une notification mobile automatique.')

page(*sections[13])
h('Captures disponibles : observations du projet')
imgs=[]
for name in ['capacite_reelle_1525.png','meteo_reelle_detail.png']:
    path=ASSETS/name
    if path.exists():
        img=Image(str(path),width=165,height=339); imgs.append(img)
if imgs:
    story.append(Table([imgs],colWidths=[250]*len(imgs)))
add('Figure 3. Captures PC existantes avec émulation mobile : à gauche, capacité sans météo ; à droite, détail du nuage météo après correction. Elles documentent des relevés antérieurs à celui de la page 14 et ne constituent pas des captures natives de cette rédaction. Sources : outputs/validation_dashboard/capacite_reelle_1525.png et meteo_reelle_detail.png.','CapB')
h('Sources internes et source modifiable')
add('README.md ; modules Python et backend/ ; frontend/src/ ; tests/ ; logs/backend.log et logs/alertes.log ; CSV bruts et enrichis ; manifestes outputs/backend/. Les différences entre le README historique et le code actuel ont été arbitrées en faveur du code et des traces disponibles.','SmallB')
add('Source modifiable : docs/generer_rapport.py. Les figures sont copiées dans docs/rapport_assets/. Le relevé chiffré et sa provenance sont conservés dans docs/rapport_donnees_verifiees.json. Génération : Python 3.12 avec reportlab ; contrôle PDF par pypdf et PyMuPDF. Aucun secret ni contenu du fichier meteo_secret.py n’est lu par le générateur.','SmallB')
code("& '.\\.venv\\Scripts\\python.exe' docs/generer_rapport.py")

def footer(c, doc):
    c.saveState();w,h=doc.pagesize
    if doc.page>1:
        c.setFont('Body',8); c.setFillColor(GREY);c.drawString(45,h-28,'L’Alerte Vélib’  |  Python & Scripting')
        c.setStrokeColor(colors.HexColor('#dce5e2'));c.line(45,40,w-45,40)
    c.setFont('Body',8);c.setFillColor(GREY);c.drawString(45,25,'Rapport technique - 03 décembre 2026');c.drawRightString(w-45,25,str(doc.page));c.restoreState()
doc=SimpleDocTemplate(str(OUT/'Rapport_Application_Alerte_Velib.pdf'),pagesize=(595.276,841.89),leftMargin=45,rightMargin=45,topMargin=55,bottomMargin=55,title='L’Alerte Vélib’ - Rapport Python & Scripting',author='Projet L’Alerte Vélib’')
doc.build(story,onFirstPage=footer,onLaterPages=footer)
print('PDF créé :', OUT/'Rapport_Application_Alerte_Velib.pdf')
