# Exploitation et migration

## Déploiement sur la LXC

La cible reste une LXC Linux avec Docker Engine et Compose v2 fonctionnels.
Le même code tourne localement avec Python et en production dans les deux
services `bose-radio` (proxy, interface web et API) et `bose-buttons` (listener).
Il n'y a pas de troisième conteneur web à ajouter : l'interface est servie par
`bose_radio.py serve` (via `soundtouch.server`), sur le même port que les flux radio.
Le point d’entrée, le paquet `soundtouch/` et les ressources `web/` doivent être
installés ensemble ; le Dockerfile Python copie ces trois éléments.
VS Code et les dépendances de débogage ne sont pas requis
sur la LXC. Le lanceur `scripts/dev.py` sert uniquement au lancement local.

Installer le dépôt dans un dossier dédié de la LXC, puis suivre la procédure de
migration ci-dessous si une ancienne stack existe déjà. Pour une installation
neuve : lancer `python3 scripts/init_config.py`, renseigner les quatre JSON, puis
exécuter `docker compose config` et `docker compose up -d --build`.
Utiliser un `.env` propre à la LXC avec les chemins de cette installation ; ne pas
copier les données ou les réglages de test du Mac sur une installation existante.

Le réseau hôte de Compose est celui de la LXC : `proxy_host` doit annoncer son
IP LAN joignable depuis les enceintes. Vérifier l'accès à l'interface avec
`http://<IP-LXC>:8077/`, puis aux API Bose depuis la LXC sur les ports 8090/8091
et au WebSocket sur 8080. Conserver l'interface et l'API sur le réseau local.
Les contraintes de Docker imbriqué dépendent de la configuration de l'hôte LXC ;
elles restent à vérifier sur le serveur avant le premier déploiement.

## Passer de l'ancienne stack à cette organisation

Cette préparation a été faite sur la copie du Mac. Le serveur n'a pas été modifié.
Ne pas copier aveuglément ce dossier sur une stack en fonctionnement : les chemins
et Dockerfiles ont changé.

1. Sauvegarder le dossier complet de la stack sur le serveur, y compris les JSON,
   l'état de lecture et les anciens exports XML.
2. Arrêter l'ancienne stack avec `docker compose down`, depuis son dossier actuel.
3. Installer le nouveau code dans un dossier distinct, puis exécuter
   `python3 scripts/init_config.py`.
4. Copier les **quatre JSON actuels du serveur** (`config.json`, `speakers.json`,
   `stations.json`, `presets.json`) dans `config/` en remplaçant les modèles locaux.
   Le serveur peut avoir évolué depuis la copie sur le Mac.
5. Copier l'ancien `state.json` dans `data/state.json` si sa conservation est utile.
   Son absence est acceptée ; Python le créera lors d'un enregistrement de lecture.
6. Vérifier `.env`, puis `docker compose config`. Les dossiers source doivent exister.
7. Démarrer avec `docker compose up -d --build`. Une reconstruction est nécessaire
   pour cette migration, car les chemins de configuration dans le code ont changé.
8. Vérifier les logs, `/api/status`, puis les boutons sur chaque enceinte séparément.
   Conserver l'ancien dossier pour pouvoir revenir à la stack précédente.

Les noms de conteneurs et le port restent identiques : arrêter l'ancienne stack
avant de lancer la nouvelle. La migration n'écrit aucune présélection dans les Bose.

### Ancienne installation avec seulement le proxy/presets et le listener

Avant la migration, relever les noms et montages réels, sans supposer que les
conteneurs de l'ancienne installation portent les noms du nouveau Compose :

```bash
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Ports}}'
docker inspect NOM_ANCIEN_CONTENEUR --format '{{json .Mounts}}'
```

Sauvegarder aussi les fichiers des montages situés hors du dossier de l'ancienne
stack. S'ils sont uniquement dans le conteneur, les extraire avec `docker cp`
avant de supprimer celui-ci. Les quatre JSON du serveur font référence ; ne pas
les remplacer par les configurations du Mac ou les modèles.

Pour transférer le code sans publier les réglages privés, pousser le commit du
Mac sur le dépôt Git, puis cloner ce dépôt dans un **nouveau dossier** de la LXC.
Autre possibilité sans push : créer une archive du commit sur le Mac avec
`git archive --format=tar.gz --output=/tmp/bose-soundtouch-code.tar.gz HEAD`,
la transférer par `scp` et l'extraire dans le nouveau dossier de la LXC.
Cette archive contient uniquement les fichiers versionnés.

Suivre ensuite les étapes 1 à 7 ci-dessus. Après le démarrage :

```bash
docker compose ps
docker compose logs --tail=50 bose-radio bose-buttons
curl -fS http://127.0.0.1:8077/ -o /dev/null
curl -fS http://127.0.0.1:8077/api/status
```

Adapter `8077` si `proxy_port` est différent. Depuis un navigateur du réseau local,
ouvrir `http://<IP-LXC>:8077/`, tester une station sur une enceinte puis le mode
**Toutes**, et vérifier les boutons physiques. Le port doit être accessible depuis
le LAN et les enceintes ; le réseau hôte ne demande pas de mapping Docker.
Ne laisser tourner qu'un seul listener pour les mêmes enceintes.

En cas de problème, arrêter la nouvelle stack avec `docker compose down`, puis
relancer l'ancienne avec `docker compose up -d` depuis son dossier sauvegardé.
Conserver les anciens fichiers et images jusqu'à validation de la migration.

## Opérations courantes

```bash
docker compose ps
docker compose logs -f --tail=20 bose-buttons bose-radio
curl -sS http://127.0.0.1:8077/api/status
```

- `config/presets.json` est relu par le listener à chaque événement de bouton.
- Le bouton **⚙** de l'interface permet de modifier `config/speakers.json`.
  Le proxy reprend les changements à la prochaine requête ; le listener recharge
  ses connexions sous deux secondes, même si la liste est vide au démarrage.
- `config/config.json` est relu par le proxy à chaque requête et par le listener
  sous deux secondes. Pour changer le port d'écoute ou l'activation du watchdog,
  redémarrer le proxy : `docker compose restart bose-radio`.
- Après modification de `config/stations.json`, redémarrer le proxy par précaution :
  `docker compose restart bose-radio`.
- Un changement JSON ne nécessite pas de reconstruire les images.
- Après changement du code ou des Dockerfiles : `docker compose up -d --build`.
- Pour tester des modifications locales sans commit sur une stack déjà à jour,
  transférer les fichiers de code concernés dans le dossier de la stack sur la
  LXC. Pour une modification limitée à Python et à l’interface web, lancer
  `docker compose up -d --build --no-deps bose-radio` depuis ce dossier.
  La recréation du proxy peut interrompre une lecture en cours.
- Après changement de `.env` ou de Compose : `docker compose up -d` pour recréer
  les conteneurs avec les nouveaux montages.

La recherche de stations TuneIn passe par le proxy Python. Pour l’utiliser,
le conteneur `bose-radio` doit pouvoir joindre `opml.radiotime.com` en HTTPS.

Pour envoyer une commande Python dans le conteneur :

```bash
docker compose exec bose-radio python3 bose_radio.py status "Nom enceinte"
docker compose exec bose-radio python3 bose_radio.py play groove-salad "Nom enceinte" --volume 15
```

La commande `play` est une commande UPnP directe ; pour changer de source, le
firmware peut nécessiter une transition préalable vers `INVALID_SOURCE`, gérée
par le listener des boutons. Éviter les commandes répétées rapidement.

## Boutons et diagnostic

### Connexion des boutons après une coupure

L'ouverture de l'interface déclenche une vérification ponctuelle des WebSockets
par le listener : attente d'un pong correspondant au ping (trois secondes au
maximum), puis une seule recréation de connexion si nécessaire, avec le même
délai maximal de vérification. Les demandes simultanées pour une même enceinte
partagent la vérification. Aucun ping périodique ni flux audio n'est ajouté.

Si la reprise échoue, la socket est terminée et les tentatives automatiques sont
suspendues pour cette enceinte. Rallumer l'enceinte, puis utiliser **Connecter**
dans **⚙ → Enceintes**, ou rouvrir/recharger l'interface. Un changement des réglages
qui recrée la connexion lève aussi cette suspension. En dehors de cette suspension,
une fermeture WebSocket détectée conserve la reconnexion automatique après cinq
secondes. Une coupure silencieuse reste possible tant qu'aucune vérification
ponctuelle n'est demandée.

L'accueil et le sous-menu Enceintes affichent un SVG de warning orange à droite
du nom en cas de problème. Chaque enceinte reste sur une seule ligne, sans texte
de statut supplémentaire. Un message sous la recherche, avant la liste, nomme les
enceintes concernées, même lorsqu'un filtre de recherche masque certaines lignes.
Il distingue les enceintes injoignables des connexions aux boutons physiques non
confirmées, qui permettent toujours la lecture depuis l'interface. Il invite à
utiliser Connecter et s'adapte au singulier ou au pluriel ; il disparaît après
rétablissement des connexions. Le détail est aussi disponible dans l'infobulle du warning
et son libellé accessible. Le bouton **Connecter** utilise une icône de lien,
sans texte visible, à gauche du bouton Modifier, uniquement pour les enceintes en
alerte. Pendant une vérification (à l’ouverture ou via Connecter), un voile léger
recouvre l’écran et une icône de chargement tourne au centre, au-dessus des fenêtres
ouvertes. Les interactions sont temporairement bloquées sans griser les boutons ; le
voile disparaît aussi en cas d’échec. L’animation est désactivée si le système demande
de réduire les mouvements. La disponibilité
de lecture reste indépendante du WebSocket des boutons. Le rafraîchissement
existant consulte l'état mémorisé du listener, sans lui demander de ping.
Une enceinte détectée injoignable par l'état de lecture désactive les presets
de l'accueil pour cette enceinte et pour **Toutes** ; sélectionner une autre
enceinte permet de continuer à l'utiliser seule.

Le listener expose son contrôle HTTP uniquement sur `127.0.0.1:8078`, utilisé par
Python via `GET /api/buttons` et `POST /api/buttons/check` côté interface.
Le port peut être changé avec `BOSE_BUTTONS_PORT` dans `.env` : il doit être
identique pour les deux services et libre sur l'hôte. Les scripts lancés
directement doivent recevoir cette variable dans leur environnement.
L'arrêt du listener laisse l'interface utilisable et affiche son indisponibilité.

Cette évolution nécessite de reconstruire **les deux images** avec
`docker compose up -d --build`. Le Dockerfile Node embarque désormais aussi
`listener_control.js`. Aucun redémarrage des enceintes ni changement de leurs
présélections internes n'est requis pour le déploiement.

Tests sans matériel : `node tests/test_listener_control.js` complète les suites
existantes et les tests Python `test_buttons.py`. La réponse ping/pong des Bose
et la reprise après coupure électrique restent à valider sur Linux/LXC.

### Recherche d’enceintes depuis l’interface

Dans **⚙ → Enceintes → Ajouter**, **Rechercher sur le réseau** effectue une recherche
SSDP à la demande, sans dépendance supplémentaire. Le serveur envoie une requête
multicast UDP vers `239.255.255.250:1900`, attend les réponses pendant quatre secondes,
puis lit `/info` sur le port 8090 des adresses ayant répondu. La recherche traite
au maximum 32 adresses, avec huit lectures simultanées et un délai de socket de
1,5 seconde par lecture. Aucun balayage de sous-réseau ni recherche permanente.
La liste des résultats est dédupliquée par `deviceID`. Une sélection préremplit le
formulaire ; seul **Enregistrer** modifie la configuration et permet au listener de
reprendre l’enceinte. Les nouvelles enceintes commencent sans preset.

La recherche part de la machine qui héberge Python, pas du navigateur. Elle dépend
du passage du multicast sur le LAN, du pare-feu et des interfaces réseau du serveur.
Le Compose utilise déjà le réseau hôte ; en LXC, vérifier également le bridge de
l’hôte et l’absence d’isolation Wi-Fi ou de VLAN bloquant le multicast.
Si aucun résultat n’apparaît, saisir l’IPv4 de l’enceinte et utiliser **Récupérer les
informations depuis cette IP**, ou compléter le formulaire manuellement.
Les lectures d’identité utilisent directement une IPv4 locale, sans proxy HTTP ni
redirection. Elles ne lancent ni n’arrêtent la lecture.
Une recherche simultanée est refusée avec une invitation à réessayer.

Cette fonction est couverte par des tests simulés ; son fonctionnement réseau réel
sur Mac et Linux/LXC reste à valider lors d’un essai matériel demandé explicitement.

### Presets et lecture

Les stations jouées sont définies dans `config/presets.json`, avec une liste `default` pour l’affichage **Toutes** et une liste
indépendante par nom d’enceinte pour ses boutons physiques. Le bouton **Presets** de
l’interface permet de modifier chaque liste sans redémarrage : toucher un bouton,
puis une station pour enregistrer immédiatement. Le catalogue et le sélecteur de
stations sont triés par nom et disposent d’une recherche. Un bouton absent ou `null`
dans une liste individuelle reste sans affectation ; il n’hérite plus de `default`.

Le fichier contient uniquement les listes, sans numéro de version ni conversion
automatique. Modifier `default` ne change aucune affectation d’enceinte. Une nouvelle
enceinte commence sans preset ; les listes d’enceintes retirées restent conservées
pour un éventuel réajout. Les modèles contiennent des listes indépendantes pour
les deux enceintes fictives d’exemple.

Un bouton doit également avoir une présélection interne Bose pour émettre
l’événement attendu. Un changement dans le JSON ne programme pas cette
présélection interne.

- `http://<IP-enceinte>:8090/presets` : présélections internes.
- `http://<IP-enceinte>:8090/now_playing` : source et état de lecture.
- Logs du listener : bouton reçu et station choisie.
- Logs du proxy : requête de lecture et ouverture du flux amont.

Les identifiants TuneIn internes doivent être distincts entre boutons. Sur la
première enceinte, un redémarrage électrique puis celui du listener a été nécessaire
après ajout des boutons. Les exports XML dans `local/backups/` sont documentaires :
ne pas les réinjecter tels quels dans l'API.

## Sauvegardes et confidentialité

Conserver une copie privée de `config/`, `.env`, `data/` et `local/` : ces éléments
ne sont pas sauvegardés par un push Git. Les historiques originaux sont conservés
intacts dans `local/history/`, et les anciens fichiers `.backup`, `.orig` et les
exports Bose dans `local/backups/`. Ils peuvent contenir des IP, identifiants de
matériel ou autres informations personnelles.

`.dockerignore` exclut également ces dossiers et configurations du contexte de
construction. Les images ne contiennent que le code et les dépendances ; la
configuration effective est montée en écriture pour le proxy (configuration des
enceintes depuis l'interface) et en lecture seule pour le listener. Le dossier `data/` est monté
en écriture pour permettre aussi la suppression de `state.json` lors d'un arrêt.
