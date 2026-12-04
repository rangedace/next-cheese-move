# Périmètre de redistribution

## Code d’origine

L’arbre du commit e86eceb et le README de tenmeh/chess-screenshot-to-move ne contiennent ni fichier de licence ni mention accordant une licence de redistribution. L’autorisation de publier une image dérivée n’est donc pas établie. Le workflow conserve GHCR désactivé par défaut. Obtenir une autorisation couvrant les sources et les gabarits ou une licence amont compatible avant diffusion du dérivé. [Projet original](https://github.com/tenmeh/chess-screenshot-to-move) · [Documentation GitHub](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository)

## Moteur, reconnaissance et illustrations

- Stockfish 19 est fourni sous GPLv3. Le Dockerfile vérifie les empreintes des archives universelles amd64 et arm64 et copie le texte de licence dans l’image. Pour distribuer les binaires, prévoir aussi la fourniture du code source correspondant, des ressources nécessaires à sa reconstruction et des notices selon les termes applicables. [Release sf_19](https://github.com/official-stockfish/Stockfish/releases/tag/sf_19)
- Le module Python chess 1.11.2 est sous GPLv3 ou ultérieure. Il est importé par le backend. Vérifier la compatibilité des droits sur l’ensemble de l’œuvre distribuée. [python-chess](https://github.com/niklasf/python-chess)
- Les dessins cburnett sont de Colin M. L. Burnett. Les SVG du frontend proviennent de chess.svg. Les deux bibliothèques supplémentaires sont des gabarits numériques dérivés de ces dessins. python-chess documente les options GFDL, BSD et GPL. [Documentation des pièces](https://python-chess.readthedocs.io/en/stable/svg.html)
- Streamlit, streamlit-paste-button et PyMuPDF appartiennent au parcours historique. Les images web de production n’installent pas ces trois paquets. Une redistribution des outils historiques avec leurs dépendances requiert sa propre revue, notamment PyMuPDF sous AGPL ou licence commerciale. [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/about.html#license-and-copyright)

## Inventaire de l’application web

Les versions du backend proviennent de l’environnement Linux de l’image. Les métadonnées des distributions installées déclarent les licences suivantes :

| Composants | Déclaration |
|---|---|
| FastAPI, annotated-doc, annotated-types, AnyIO, h11, Pydantic, pydantic-core, typing-inspection | MIT |
| Click, idna, psutil, Starlette, Uvicorn | BSD-3-Clause |
| Pillow | MIT-CMU |
| NumPy | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0, avis complémentaires des bibliothèques binaires de la roue |
| opentelemetry-api | Apache-2.0 |
| typing_extensions | PSF-2.0 |
| chess | GPL-3.0+ |

Le fichier package-lock.json indique les versions exactes et les licences déclarées pour les dépendances npm et leurs variantes optionnelles. L’inventaire contient MIT, ISC, BSD, Apache-2.0, MPL-2.0, LGPL-3.0-or-later, BlueOak-1.0.0, Python-2.0, CC-BY-4.0, CC0 et des expressions combinées. Next.js, React, Tailwind et shadcn/ui sont sous MIT, chess.js sous BSD-2-Clause, Lucide sous ISC avec les attributions Feather applicables. Le composant Button local utilise la composition Radix Slot et CVA. [Lockfile du frontend](../frontend/package-lock.json)

Avant publication, archiver les textes de licence et attributions des composants **effectivement livrés** dans les deux images finales, y compris Node, Python, Debian, bibliothèques natives, fontes éventuelles, artwork et dépendances intégrées aux bundles. Rendre disponibles les sources correspondantes selon les conditions des licences concernées. L’inventaire des métadonnées et le contrôle manuel du workflow ne constituent pas une autorisation de l’auteur amont.
