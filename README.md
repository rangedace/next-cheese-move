# ChessVision

Atelier d’analyse d’échecs auto-hébergé. Importez une capture, corrigez les pièces sur l’échiquier et explorez les suites de Stockfish. Le calcul, la reconnaissance et le stockage s’exécutent sur votre serveur CPU. L’atelier est destiné à l’entraînement et à la revue après partie.

## Démarrage

Depuis la racine du dépôt avec Docker Engine et le plugin Compose v2 sur Linux amd64 ou arm64 :

```sh
docker compose up -d --build
docker compose ps
curl http://127.0.0.1:3000/api/health
```

Ouvrez **http://127.0.0.1:3000**. Le premier build nécessite Internet pour les images de base, les paquets et le moteur. Le démarrage des images construites fonctionne hors ligne. Les deux services s’exécutent sous des utilisateurs non-root. Un seul port est publié, sur la boucle locale IPv4.

Copiez `.env.example` dans `.env` pour personnaliser les limites. Après modification, relancez `docker compose up -d`. Les valeurs par défaut visent un serveur de 2 vCPU / 2 Go de RAM en fonctionnement. 4 vCPU / 4 Go offrent davantage de marge, notamment pour la construction du frontend Next.js.

## Analyser une position

- Cliquez sur deux cases ou déplacez une pièce. L’échiquier applique les coups légaux avec chess.js et propose les quatre promotions. La liste des coups et l’export PGN apparaissent après le premier coup joué. Le bouton **Échiquier vert** permet de personnaliser le thème par défaut et mémorise le choix dans le navigateur.
- Utilisez **Coup précédent** et **Coup suivant**, ou cliquez sur un coup dans la liste pour revoir la position. Si vous jouez un coup différent depuis une position antérieure, ce coup remplace la suite dans la session. L’export PGN contient la ligne complète, même quand l’échiquier affiche une position antérieure.
- Pour charger un FEN complet, remplacez le champ sous l’échiquier et appuyez sur Entrée. L’éditeur permet aussi de placer et d’effacer les pièces, y compris si la reconnaissance produit une position temporairement illégale.
- Déposez un PNG, JPEG ou WebP, utilisez le sélecteur de fichier ou collez avec Ctrl+V / Cmd+V. Le bouton de lecture du presse-papiers utilise les permissions du navigateur et nécessite HTTPS ou une origine locale compatible.
- Choisissez le profil de reconnaissance. ChessVision présélectionne **Chess.com – Neo** si ce profil est présent. Sur une installation neuve, la sélection commence sur **Lichess · cburnett**. Pour calibrer Chess.com ou un jeu personnalisé, importez la position initiale **de ce jeu**, indiquez son orientation et enregistrez un profil nommé.
- Le cadrage automatique recherche une grille alternée dans l’image et peut échouer avec des overlays, des décorations ou des thèmes à faible contraste. Tracez alors un carré du coin de l’échiquier jusqu’au coin opposé sur l’aperçu. Le champ accepte aussi `x,y,côté` en pixels de l’original. Si les coordonnées de rang sont absentes, vérifiez l’orientation proposée ou choisissez explicitement les pièces du bas avant reconnaissance.
- Le pourcentage de confiance est la moyenne des similarités de cases et des scores de détection de vide. C’est un **score heuristique**, sensible au nombre de cases vides. Vérifiez les pièces et choisissez le trait. Les réglages de roque et de prise en passant démarrent sur « aucun » pour une capture. Ajustez-les sous **Roque et prise en passant** si la position le demande. Les compteurs démarrent à 0 et 1 et sont modifiables dans le FEN.
- Cliquez sur **Lancer l’analyse** pour valider la position et démarrer Stockfish. La flèche verte correspond à la variante nº 1 du joueur au trait. Les évaluations sont affichées en pions du point de vue des Blancs. Un score positif favorise les Blancs et un score négatif les Noirs. Au trait des Noirs, une variante à −1,50 leur est donc plus favorable qu’une variante à −0,80. Les scores `M+3` et `M-3` indiquent respectivement un mat des Blancs ou des Noirs en trois coups.

| Mode | Temps maximal | Profondeur cible | Variantes |
|---|---:|---:|---:|
| Rapide | 1 s | 20 | 1 |
| Standard | 5 s | 20 | 3 |
| Approfondi | 30 s | 30 | 3 |

Le premier plafond atteint termine la recherche. Une position avec peu de coups légaux peut produire moins de variantes. Les préférences du moteur sont communes à cet atelier. Le thème est mémorisé par navigateur. L’historique permet d’ouvrir, relancer et supprimer une analyse terminée. Une annulation arrête le processus actif. Le benchmark de la vue Système analyse la position initiale avec une variante, une cible maximale de 20 et jusqu’à 3 s. Son résultat en NPS reste en mémoire jusqu’au redémarrage du backend.

## Architecture et ressources

Next.js relaie les appels relatifs `/api/*` et leurs flux SSE vers FastAPI sur le réseau Docker privé. Stockfish 19 communique en UCI via python-chess. Le Dockerfile choisit le binaire universel Linux correspondant à l’architecture, vérifie son SHA-256 et l’intègre à l’image. Ce binaire sélectionne les optimisations de la machine au lancement. Les services n’utilisent aucune API externe lors de l’analyse. La télémétrie Next.js est désactivée. [Stockfish](https://stockfishchess.org/download/)

| Variable | Défaut | Effet |
|---|---:|---|
| APP_PORT | 3000 | Port hôte du frontend |
| STOCKFISH_THREADS | 2 | Plafond par analyse, maximum 16 |
| STOCKFISH_HASH_MB | 256 | Plafond du hash par analyse, de 32 à 2048 Mo |
| STOCKFISH_MAX_DEPTH | 30 | Profondeur maximale, configurable jusqu’à 40 |
| STOCKFISH_MAX_ANALYSIS_SECONDS | 30 | Budget maximal, de 1 à 300 s |
| MAX_CONCURRENT_ANALYSES | 1 | Nombre de recherches simultanées |
| MAX_UPLOAD_SIZE_MB | 10 | Limite de taille du corps image au relais et à l’API |
| BACKEND_CPUS / FRONTEND_CPUS | 2 / 1 | Quotas CPU des deux services |
| BACKEND_MEMORY / FRONTEND_MEMORY | 1280m / 320m | Plafonds mémoire des conteneurs |

La vue Système présente le quota CPU, la mémoire du conteneur, sa marge disponible et les recherches actives. Les limites effectives tiennent compte de l’affinité CPU, des cgroups et du partage du budget entre les recherches. Augmentez la mémoire backend avant de relever le hash ou la concurrence. Une configuration incapable d’allouer le minimum de 32 Mo par recherche fait échouer le démarrage. Gardez un seul worker Uvicorn pour que l’admission des tâches soit commune à tous les clients.

Le serveur réutilise les moteurs disponibles. Chaque recherche a un budget UCI, une échéance de supervision et une limite de concurrence. Une limite globale de 30 démarrages par minute couvre analyses et benchmarks. L’image est décodée dans un processus temporaire sous délai de 25 secondes. La lecture vérifie le format réel et refuse animations, côtés supérieurs à 8192 px et images de plus de 12 mégapixels. Les captures restent en mémoire.

## Cloudflare Tunnel et Access

Créez une application **Self-hosted** dans Cloudflare Access pour le nom d’hôte entier, avec une politique Allow limitée aux utilisateurs autorisés, avant de rendre la route publique. Le frontend et toute l’API partagent ce nom. Les utilisateurs admis partagent l’historique, les profils et les réglages. [Documentation Cloudflare](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/self-hosted-public-app/)

Pour un `cloudflared` sur l’hôte, ajoutez la règle avant le dernier catch-all du tunnel existant :

```yaml
ingress:
  - hostname: chess.example.com
    service: http://localhost:3000
  - service: http_status:404
```

Si le résolveur privilégie IPv6, utilisez `http://127.0.0.1:3000`. Associez le DNS du sous-domaine au tunnel. Pour un tunnel géré depuis le tableau de bord, configurez le même nom public et le même service HTTP. HTTPS se termine chez Cloudflare. Préservez le Host public, notamment avec un reverse proxy intermédiaire. Transmettez le flux SSE sans buffering, compression différée ou cache de `/api/*`. Le proxy applicatif ignore les en-têtes entrants X-Forwarded-For et X-Forwarded-Proto. Il construit uniquement des chemins relatifs et n’utilise pas d’adresse client fournie dans un en-tête pour autoriser des opérations.

**Tunnel dans un autre conteneur.** Attachez uniquement le frontend et le connecteur à un réseau dédié commun. Exemple de `compose.override.yml` pour Compose 2.24.4 ou ultérieur avec un réseau `cloudflare-tunnel` déjà présent côté connecteur :

```yaml
services:
  frontend:
    ports: !reset []
    networks:
      tunnel:
        aliases: [chessvision-web]
      private: {}
      web: {}
networks:
  tunnel:
    external: true
    name: cloudflare-tunnel
```

Utilisez alors `service: http://chessvision-web:3000`. La suppression de la publication du port évite même l’accès depuis le port de boucle locale. Réservez ce réseau aux services de confiance. Pour empêcher le contournement d’Access depuis Internet, conservez la liaison loopback ou supprimez le port publié, fermez les redirections NAT et ports entrants de l’origine, et vérifiez que les autres reverse proxies ou noms DNS ne routent pas vers l’atelier. L’administrateur de l’hôte et les conteneurs ayant accès au réseau de l’origine restent de confiance.

## Persistance et exploitation

Le volume nommé `studio` contient `/data/studio.sqlite3`, son journal WAL, les profils (gabarits compressés), l’historique et les réglages. `docker compose down` suivi de `up -d` conserve le volume. `down -v` le supprime. Conservez le même nom de projet Compose lors des mises à jour.

Sauvegarde cohérente du service en fonctionnement :

```sh
docker compose exec -T backend python -c "import sqlite3; a=sqlite3.connect('/data/studio.sqlite3'); b=sqlite3.connect('/tmp/chessvision-backup.db'); a.backup(b); b.close(); a.close()"
docker compose cp backend:/tmp/chessvision-backup.db ./chessvision-backup.db
```

Consultez `docker compose logs backend frontend` et `/api/health` pour diagnostiquer un démarrage. Les erreurs 413, 422 et 429 signalent respectivement un corps trop volumineux, une entrée invalide et une ressource occupée ou limitée.

## API et développement

Le schéma OpenAPI est accessible sur `/api/openapi.json`. Les uploads utilisent le corps binaire de l’image. Exemple de requête de reconnaissance :

```sh
curl -H 'Content-Type: image/png' --data-binary @position.png 'http://127.0.0.1:3000/api/recognize?profile=default&orientation=auto'
```

| Routes sous /api | Usage |
|---|---|
| POST recognize, calibrate | Position reconnue ou nouveau profil nommé |
| GET templates, DELETE templates/{id} | Profils disponibles |
| POST analyze | Envoyer un FEN complet et un objet settings, recevoir un id |
| GET analyze/{id}/stream, DELETE analyze/{id} | Instantanés SSE de la recherche et annulation |
| GET history?offset=0, DELETE history/{id} | Historique paginé par 50 |
| GET et PUT settings | Paramètres communs persistants |
| GET health, GET system, POST system/benchmark | Santé, ressources et benchmark supervisé |

Avec Python 3.13, Node 22 à jour et un binaire Stockfish local :

```sh
python -m pip install -r backend/requirements.txt pytest httpx ruff playwright
STOCKFISH_PATH=/chemin/vers/stockfish python -m pytest -q
ruff check backend tests
(cd frontend && npm ci && npm run lint && npm run typecheck && npm test)
docker compose up -d --build --wait
python tools/smoke.py
playwright install chromium
python tools/browser_smoke.py
```

Exécutez les tests navigateur contre une instance de test. Ils y créent une analyse et déclenchent un benchmark. Les tests backend utilisent SQLite dans un répertoire temporaire et un vrai processus Stockfish. Pour le développement hors Docker, lancez `uvicorn backend.app:app` avec `STOCKFISH_PATH` configuré, puis `npm run dev` dans `frontend` avec `BACKEND_URL=http://127.0.0.1:8000` dans l’environnement du serveur Next.js.

## Audit et publication

Le dépôt initial au commit `e86eceb` contenait Streamlit, les CLI, les modules de découpage, de classification, de FEN et de rendu, un téléchargeur de moteur et la bibliothèque de gabarits. Il comprenait un générateur de positions de test, sans corpus de captures annotées. Le parcours web réutilise la classification par corrélation après soustraction du fond et la calibration par position initiale. Il ajoute la localisation de la grille, deux échelles de gabarits cburnett rendues dans Chromium et l’édition avant calcul. Les outils historiques et leurs commandes sont conservés. [Guide des outils d’origine](docs/legacy.md)

GitHub Actions construit les deux images et démarre Compose sur un runner Linux amd64 à chaque push ou pull request. La CI vérifie aussi Python, TypeScript, le parcours navigateur, le flux SSE et SQLite. Le job GHCR est conditionné à un déclenchement manuel sur main et à la variable de dépôt `GHCR_LICENSE_CLEARED=true`. Examinez et résolvez les droits de redistribution avant de l’activer. Les images sont alors identifiées par le SHA du commit. [Workflow](.github/workflows/ci.yml) · [Audit des licences](docs/licences.md)
