# Bose SoundTouch — radios et boutons locaux

Cette adaptation du projet [fredgaiotti/bose-soundtouch](https://github.com/fredgaiotti/bose-soundtouch)
permet de lancer des radios avec les six boutons physiques de Bose SoundTouch 10.
Deux services tournent sur un serveur Linux : un proxy Python qui relaie le MP3
à la demande, et un listener Node.js qui reçoit les événements des enceintes.
La Bose décode le son ; aucun transcodage ni flux radio permanent n'est ajouté.
Les radios Internet, et TuneIn pour les sources `tunein:…`, restent nécessaires.

Les scripts Python et Node restent à la racine pour garder les commandes simples.

```text
bose_radio.py            Point d’entrée des commandes Python
soundtouch/             Modules Python : configuration, Bose, lecture, proxy et API
web/                    Interface : index.html, styles.css et app.js
button_listener.js      Écoute des boutons physiques
listener_control.js     Vérification ponctuelle et contrôle local des connexions
compose.yml             Stack Linux : proxy + listener
config/                 Modèles versionnés et configuration locale ignorée
  *.example.json        Modèles à copier pour une nouvelle installation
  *.json                Configuration effective, hors Git
docker/                 Recettes de construction des deux images
scripts/init_config.py  Initialisation sans écraser les fichiers existants
data/                   État de lecture persistant, hors Git
docs/                   Fonctionnement, exploitation et état du projet
examples/               Services systemd, launchd et tâches Windows
local/                  Historiques de conversation et sauvegardes, hors Git
```

Le point d’entrée appelle `soundtouch.cli.main()` et conserve les commandes existantes.
`config` possède les chemins, validations, révisions et le verrou de configuration ;
`discovery` possède la découverte SSDP/mDNS et son verrou ; `device` regroupe les
primitives Bose. `playback` coordonne la lecture et l’état persistant, avec un appel
à `discovery` pour conserver l’ancienne découverte automatique si la liste est vide.
`streaming` possède le relais et le compteur de connexions ; `watchdog` décide des
reprises. `server` assemble ces modules pour les routes HTTP et `cli` pour les commandes.
Aucun import ne démarre de serveur, de thread ou d’échange réseau.

Les ressources web sont résolues depuis le projet, indépendamment du répertoire
courant. Le serveur autorise uniquement `/`, `/index.html`, `/styles.css` et `/app.js`
pour les fichiers statiques. Le JavaScript reste un script classique unique.
Pour installer ou copier le code, conserver `soundtouch/` et `web/` avec le point
d’entrée ; l’image Python les embarque également.

## Démarrage sur un nouveau serveur Linux

Prérequis : Python 3 pour préparer les fichiers, Docker Engine et Docker Compose v2.
Depuis la racine du dépôt :

```bash
python3 scripts/init_config.py
# Renseigner les IP, noms et deviceID dans config/speakers.json.
# Vérifier config/config.json, stations.json et presets.json.
docker compose config
docker compose up -d --build
docker compose logs --tail=50 bose-radio bose-buttons
curl -sS http://127.0.0.1:8077/api/status
```

Le script crée `.env` et copie les quatre modèles JSON uniquement si les fichiers
cibles sont absents. Les fichiers copiés du serveur sont déjà présents sur ce Mac :
ils n'ont pas été remplacés par les modèles.

L'adresse de l'interface web est `http://<IP-du-serveur>:8077/`.
Le contrôle segmenté permet de choisir une enceinte. À l’ouverture, si une seule
enceinte joue, elle est sélectionnée automatiquement. Si aucune ou plusieurs
enceintes jouent, la page sélectionne l’enceinte configurée par défaut, ou la
première de la liste si aucun défaut n’est configuré. Pour une lecture synchronisée,
choisir **Toutes**, puis toucher une station. Lecture et volume
principal suivent ce choix, ainsi que le bouton d’arrêt en haut à droite du bloc
de lecture, visible uniquement quand la sélection joue. En mode **Toutes**, les
curseurs de volume individuels de chaque enceinte s’affichent directement sous
le volume principal. Ils sont masqués lorsqu’une seule enceinte est sélectionnée.
Sur mobile, les boutons permettent les appuis rapides répétés sans zoom au double
toucher, notamment pour le volume ; le zoom à deux doigts reste disponible.
Lancer une station ou arrêter la lecture
sur une enceinte seule la détache de son groupe éventuel ; si elle était maître,
le groupe est dissous.

Le bouton **⚙** en haut ouvre un sous-menu **Stations / Enceintes**.
Les fenêtres de configuration et de confirmation occupent la même largeur que
l’interface principale (480 px maximum), centrées sur ordinateur, et toute la
hauteur du navigateur. Sur mobile, elles occupent toute la largeur disponible. Leur contenu
défile si nécessaire ; les boutons de fermeture ou d’annulation restent disponibles.
L’ouverture et la fermeture utilisent un fondu avec un léger déplacement vertical,
désactivés si le système demande de réduire les animations.
**Enceintes** ouvre une liste triée par nom (ordre alphabétique français), avec
une recherche insensible aux majuscules et aux accents. Le bouton d’ajout vert
avec un plus entouré blanc se trouve en haut, à droite de la recherche. Chaque
ligne affiche le nom et les icônes de modification et de retrait. L’ajout et la
modification ouvrent une fenêtre dédiée. À l’ajout, **Rechercher sur le réseau**
lance une découverte SSDP ponctuelle depuis le serveur de l’application : choisir
une enceinte préremplit son nom, son IPv4, son `deviceID` et son modèle. Les appareils
déjà configurés sont signalés par leur `deviceID` et ne peuvent pas être ajoutés
une seconde fois, même si leur nom ou leur IP a changé. Leur IP peut être corrigée
dans la fenêtre de modification existante.
La saisie manuelle reste disponible. **Récupérer les informations depuis cette IP**
lit l’identité d’une enceinte sur le port 8090, en conservant le nom local déjà saisi.
La recherche et cette lecture n’écrivent aucun fichier et ne changent pas la lecture.
**Enregistrer** applique immédiatement
le changement, puis revient à la liste. **Annuler** revient sans modifier cette
enceinte. Le retrait demande une confirmation, puis s’applique immédiatement.
Si les enceintes, leurs presets ou les réglages changent depuis l’ouverture de la
liste, l’enregistrement est refusé : fermer puis rouvrir les réglages et recommencer.
Il n’y a plus d’enregistrement global. Les champs sont le nom local,
l'adresse IPv4, le `deviceID` Bose (12 caractères hexadécimaux) et le modèle
facultatif. Le `deviceID` se trouve dans `http://<IP-enceinte>:8090/info`.
L'enregistrement écrit dans `config/speakers.json` ; aucun fichier réel n'est
modifié avant cette action. Le proxy reprend la liste à la prochaine requête et
le listener recharge ses connexions sous deux secondes, sans redémarrage.
Renommer une enceinte conserve ses presets individuels et son éventuel rôle
`master` en mettant aussi à jour les JSON concernés. Retirer une enceinte ne
coupe pas sa lecture et conserve ses presets dans le fichier pour un éventuel
réajout avec le même nom. Fermer la liste conserve les changements déjà enregistrés.
**Stations** ouvre le catalogue : ajouter une station, modifier son nom affiché et
sa source (URL HTTP(S) du flux audio ou `tunein:s12345`), ou la supprimer.
Le catalogue est trié par nom affiché (ordre alphabétique français). Un champ de
recherche filtre les noms sans tenir compte des majuscules ou des accents.
Le bouton d’ajout vert, représenté par un plus entouré blanc sans texte, se trouve à droite
du champ de recherche.
Chaque ligne affiche le titre puis les icônes de modification et de suppression.
L’ajout et la modification ouvrent une fenêtre dédiée avec le nom et la source.
À l’ajout, saisissez un nom puis cliquez sur **Rechercher sur TuneIn**.
Choisir un résultat préremplit le nom et la source `tunein:s…`. Le bouton
**Enregistrer** ajoute la station au catalogue sans l’affecter à un preset
ni lancer la lecture. La saisie manuelle du nom et de la source reste disponible.
Annuler revient au catalogue sans enregistrer.
Le nom affiché peut changer sans modifier l’identifiant interne ni les presets.
Une confirmation de suppression liste les affectations globales, individuelles et
les enceintes concernées. La suppression nettoie
également les affectations conservées d’anciennes enceintes. Les presets individuels
concernés deviennent **Sans affectation**, indépendamment de la liste globale.
Si la configuration change avant l’enregistrement ou la confirmation, une erreur
invite à recharger et confirmer à nouveau. Ces opérations ne lancent ni n’arrêtent
la lecture ; un flux déjà ouvert peut continuer, mais la station supprimée ne peut
plus être relancée. Les modifications s’appliquent sans redémarrer les services.

Le bouton **Presets**, à côté de **Stations**, ouvre le mode d’édition des six
boutons physiques. Choisir **Liste globale — toutes les enceintes** ou une enceinte,
puis toucher un preset : une fenêtre
propose les stations par nom, avec une recherche et l’option **Sans affectation**.
La station actuelle est signalée. Toucher une station enregistre immédiatement
ce preset dans la liste choisie, puis revient aux six boutons. **Annuler** dans
le sélecteur ferme sans changer l’affectation ; fermer l’éditeur principal
conserve les choix déjà enregistrés. Les erreurs d’enregistrement sont affichées
dans le sélecteur et permettent de réessayer.

La liste globale correspond au bloc `default` et détermine les numéros et l’ordre
affichés en mode **Toutes**. Chaque enceinte possède sa propre liste indépendante,
utilisée pour son affichage et ses boutons physiques. L’éditeur s’ouvre sur la liste
globale en mode **Toutes**, ou sur l’enceinte sélectionnée. Modifier une liste ne
change aucune autre liste. **Sans affectation** écrit `null` pour une enceinte ;
dans la liste globale, cette option retire l’entrée du bouton. La liste globale
reste modifiable sans enceinte configurée.

Le fichier `presets.json` contient simplement un objet `default` et un objet par
nom d’enceinte, sans numéro de version. Un bouton absent ou `null` reste sans
affectation : aucune liste ne reprend celle d’une autre. Une nouvelle enceinte
commence sans preset ; réajouter une enceinte retirée avec le même nom retrouve sa
liste conservée. Le démarrage du serveur ne modifie pas ce fichier.
Les changements mettent à jour `config/presets.json`, l’ordre des stations et les
prochains appuis sur les boutons physiques, sans redémarrage ni lancement de lecture.

La grille affiche toujours six boutons, dans l’ordre **Preset 1** à **Preset 6**.
Sous chaque numéro figure le nom de la station affectée, ou **Sans affectation**
si le bouton est absent, `null` ou référence une station inconnue. Un bouton sans
affectation ne lance aucune lecture. Une nouvelle enceinte affiche donc six
boutons **Sans affectation**, à configurer avec **Presets**. Les correspondances
propres à l’enceinte choisie sont indépendantes de `default` ; en mode **Toutes**,
l’interface affiche `default`. Les autres stations restent accessibles dans le
sélecteur de l’éditeur de presets et dans le catalogue des réglages.
Le choix explicite de toutes les enceintes active une lecture synchronisée même
si `sync` vaut `false` (ce réglage reste utilisé par les boutons physiques).

Le proxy et l'API n'ont pas d'authentification : les conserver sur le réseau local.
À chaque ouverture de l'interface, les connexions des boutons sont vérifiées une
fois (ping WebSocket ponctuel), puis recréées si nécessaire. Aucun ping périodique
n'est envoyé. Une icône ⚠ près du nom signale une enceinte injoignable ou une
connexion des boutons indisponible. **⚙ → Enceintes** reprend le même SVG orange
à droite du nom, sans ligne de statut supplémentaire par enceinte. Un message
sous la recherche liste les enceintes concernées et distingue une enceinte
injoignable d'une connexion aux boutons physiques non confirmée : dans ce dernier
cas, la lecture depuis l'interface reste disponible. Le bouton à icône de lien
**Connecter**, visible uniquement pour une enceinte en alerte, à gauche de Modifier,
permet de réessayer après avoir rallumé
l'enceinte (son nom apparaît au survol et reste accessible aux lecteurs d'écran).
Pendant la vérification, un voile léger assombrit l’écran et une icône de chargement
tourne au centre, sans griser les boutons. Une panne des seuls
boutons ne bloque pas la lecture depuis l'interface ; une enceinte détectée
injoignable bloque le lancement depuis les presets de l'accueil pour cette enceinte
et pour **Toutes**. Les autres enceintes restent utilisables individuellement.
Après un échec de la vérification et de la reconnexion, la socket est fermée et
les tentatives automatiques sont suspendues jusqu'à une nouvelle ouverture de
l'interface ou une action **Connecter** (un changement de configuration recrée
aussi les connexions concernées). Sans ouverture de l'interface, une coupure
silencieuse peut donc encore empêcher les boutons de fonctionner.

La stack utilise le réseau hôte Linux, notamment pour annoncer une adresse
accessible aux enceintes. Le Mac sert ici à développer et préparer le dépôt ;
le déploiement visé reste le serveur Linux/LXC.

## Configuration

| Fichier local | Rôle |
|---|---|
| `.env` | Chemins des dossiers montés par Compose ; voir `.env.example` |
| `config/config.json` | `proxy_host`, `proxy_port`, `sync`, `watchdog` |
| `config/speakers.json` | Noms, IP et identifiants réels des enceintes |
| `config/stations.json` | Identifiants et URL des stations |
| `config/presets.json` | Correspondance entre boutons et stations |
| `data/state.json` | Dernière intention de lecture enregistrée par Python |

`proxy_host: "auto"` détermine l'IP annoncée aux enceintes. Si l'interface choisie
est incorrecte, renseigner l'IP LAN du serveur dans `config/config.json`.
Les modèles gardent `sync: false` et `watchdog: false`, comme la stack actuelle.
Le port se règle dans le JSON ; avec le réseau hôte, il n'y a pas de mapping de port.

`.env` est lu par **Compose** et par le lanceur local `scripts/dev.py`.
Les scripts lancés directement ne chargent pas ce fichier.
Par défaut ils lisent `config/` et écrivent dans `data/`, relativement au
code. Ils acceptent aussi les variables d'environnement `BOSE_CONFIG_DIR` et
`BOSE_DATA_DIR` (cette dernière concerne Python). Compose fixe leurs valeurs
internes à `/app/config` et `/app/data`, distinctes des chemins sur l'hôte.

Les réglages locaux sont ignorés par Git ; pour partager de nouveaux réglages par
défaut, mettre à jour volontairement le modèle correspondant après vérification.
Aucun mot de passe n'est requis par cette application.

## Développement sans Docker

Python n'utilise que sa bibliothèque standard. Le listener nécessite Node.js et `ws`.

```bash
python3 scripts/init_config.py
npm ci
python3 bose_radio.py --help
python3 bose_radio.py list
python3 scripts/dev.py server
# Dans un autre terminal :
python3 scripts/dev.py buttons
```

Ouvrir `http://localhost:8077/` (ou le port défini dans `config/config.json`).
Le serveur web seul suffit pour tester l'interface ; le listener est nécessaire
pour tester les boutons physiques. Pour utiliser les enceintes depuis le Mac,
leurs IP doivent être joignables et `proxy_host` doit être l'IP LAN du Mac, ou
`auto`, plutôt que `localhost`. Le port du proxy doit être accessible aux Bose.
Éviter de lancer deux listeners pour les mêmes enceintes : arrêter celui de la
LXC pendant les essais des boutons. Les commandes de lecture et d'arrêt de
l'interface agissent sur les enceintes réellement configurées.

Dans **VS Code**, installer les extensions Python et Python Debugger de Microsoft,
sélectionner l'interpréteur Python 3, puis lancer **Bose : serveur web local** avec
F5. Les points d'arrêt fonctionnent dans les modules `soundtouch/`. Le menu
**Terminal → Exécuter la tâche** propose la préparation des fichiers et le listener
(après `npm ci`). Arrêter le serveur avec le débogueur ou Ctrl-C dans le terminal.

Pour isoler des essais, copier `.env.example` vers `.env.local`, y indiquer des
dossiers de configuration et de données distincts, puis lancer :

```bash
python3 scripts/dev.py server --env-file .env.local
```

Préparer ces dossiers avec une copie des modèles `config/*.example.json`, renommés
sans `.example`, et un dossier de données vide. Un `speakers.json` contenant `{}`
permet de tester l'affichage sans interroger d'enceinte. Dans VS Code, ajouter
`"--env-file", "${workspaceFolder}/.env.local"` à `args` pour utiliser ce fichier.
Le format pris en charge est `KEY=value`, avec guillemets facultatifs et commentaires
sur des lignes séparées ; pas d'interpolation `${…}` ni de commande shell.
Les variables déjà présentes dans l'environnement ont priorité sur le fichier.
Les chemins de dossiers relatifs sont résolus depuis la racine du projet.

`python3 bose_radio.py discover` utilise `dns-sd` sur macOS et écrit dans
`config/speakers.json`. Cette ancienne commande remplace la liste lorsqu’elle trouve
des appareils et ne récupère pas le `deviceID` : préférer l’assistant web, compatible
Mac/Linux et sans écriture avant validation. Pour une configuration manuelle, récupérer le `deviceID`
avec `http://<IP-enceinte>:8090/info`. Les définitions de services dans `examples/`
supposent que le dossier complet est installé au chemin indiqué ; adapter les chemins.

## Exploitation et état connu

Voir [le guide d'exploitation](docs/operations.md) pour migrer la stack existante,
modifier les radios et sauvegarder les réglages, et [l'état du projet](docs/project-status.md)
pour les validations et les problèmes ouverts. La documentation d'origine est
conservée dans [docs/upstream.md](docs/upstream.md) à titre de référence ; ses chemins
à la racine et ses réglages par défaut précèdent cette réorganisation.

## Git et futur dépôt GitHub

L'historique Git d'origine est conservé. Le remote `origin` pointe encore vers le
projet de fredgaiotti ; aucun commit ni envoi distant n'a été effectué ici.
Avant le premier commit, contrôler `git status` et `git diff --cached` après sélection
des fichiers. `local/`, les configurations réelles, `.env` et l'état de lecture ne
doivent pas apparaître dans les fichiers à publier.

Après création de votre dépôt GitHub, il sera possible de renommer le remote
existant en `upstream`, puis d'ajouter votre dépôt comme `origin`.

Licence MIT ; attribution et licence du projet d'origine conservées dans `LICENSE`.
