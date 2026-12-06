# MigrationTool v0.3.0

Sauvegarde documentaire locale de ChatGPT et Codex, sans API ni connexion réseau. Python 3.10+ avec Tkinter. Windows prioritaire, compatible en principe avec les autres plateformes équipées de Tk.

## Démarrage

Depuis PowerShell, après clonage :

    cd MigrationTool
    py -3 -m migrationtool

Aucune dépendance pip. Sous Linux, Tkinter peut nécessiter le paquet python3-tk.

1. Demander l'export de données ChatGPT depuis les paramètres du compte.
2. Importer le ZIP ou conversations.json. Sélectionner des chats (Ctrl / Shift), leur affecter un projet, puis exporter la sélection.
3. En option, choisir le dossier Codex (souvent %USERPROFILE%\.codex) après fermeture de Codex et/ou un dossier de documents de passation.
4. Enregistrer un nouveau ZIP, le vérifier, le restaurer dans un nouveau dossier.
5. Sur le nouveau compte, créer les projets, importer les documents de référence et copier les instructions.

## Ligne de commande

    py -3 -m migrationtool list export.zip
    py -3 -m migrationtool backup sauvegarde.zip --export export.zip
    py -3 -m migrationtool backup codex.zip --codex "$env:USERPROFILE\.codex"
    py -3 -m migrationtool verify sauvegarde.zip
    py -3 -m migrationtool restore sauvegarde.zip dossier-restaure

L'option --project filtre un nom explicite. --original inclut l'export entier ; --attachments inclut l'original et les pièces jointes repérées à l'échelle du compte. --documents ajoute un dossier choisi. La GUI permet de classer manuellement les chats et de les sélectionner. Exporter un seul projet pour créer une archive dédiée.

## Classement et recherche

Après import, classer les chats puis choisir « Enregistrer le classement » pour créer un nouveau JSON privé. Réimporter un export ultérieur puis « Charger le classement » pour retrouver les affectations. Le fichier ne contient ni texte des conversations ni jeton d'authentification, mais contient les noms de projets ; ne pas le publier. Le fichier existant n'est jamais écrasé.

La recherche plein texte optionnelle inclut toutes les branches des messages, sans distinction d'accents ni de casse. L'index de recherche reste en mémoire pendant la session. « Comparer deux archives » vérifie les deux ZIP puis liste les fichiers ajoutés, supprimés, modifiés et inchangés. Un renommage est affiché comme suppression + ajout ; ce n'est pas une sauvegarde incrémentale.

    py -3 -m migrationtool list export.zip --classification classification.json --query "diagnostic" --full-text
    py -3 -m migrationtool backup sauvegarde.zip --export export.zip --classification classification.json --project "Mon projet"
    py -3 -m migrationtool compare ancienne.zip nouvelle.zip

## Métadonnées et pièces jointes

« Inventaire de l’export » affiche les projets et les références structurées de fichiers (toutes branches) avec états matched, ambiguous ou missing. Les noms explicites de projet priment ; un project_id peut être résolu via un enregistrement id/nom unique dans projects.json ou un tableau projects intégré. Les conflits restent non classés.

Cocher « Pièces jointes liées à la sélection uniquement » pour copier les candidats uniques des conversations sélectionnées sans intégrer l'export complet ni les pièces jointes non associées. Ce mode est exclusif des options de sauvegarde du compte entier. Un index dans linked_attachments/index.json indique les références et chemins archivés. Les références manquantes/ambiguës ne sont pas copiées. Le rapprochement utilise des IDs structurés et conventions de noms de fichiers, jamais le texte libre. Les adaptateurs restent à confirmer sur des exports réels expurgés.

    py -3 -m migrationtool inspect export.zip
    py -3 -m migrationtool backup projet.zip --export export.zip --project "Mon projet" --linked-attachments

## Confidentialité et limites

Les archives sont privées mais **non chiffrées**. Les conversations, sessions, pièces jointes et exports bruts peuvent contenir des secrets même si certains noms de fichiers sont exclus. Ne jamais les publier sur GitHub. Examiner les fichiers et utiliser un stockage chiffré. L'original complet contient potentiellement tous les chats du compte, même si une sélection est active. Les pièces jointes ne sont associées que pour les formats de références reconnus et les correspondances uniques. Les projets sans nom explicite ni correspondance unique de métadonnées restent non classés. La configuration Codex n'est pas copiée automatiquement, car elle peut contenir des secrets. Fournir une copie expurgée dans Documents si nécessaire.

Markdown et HTML représentent la branche active ; le JSON conserve l'objet complet et ses branches alternatives. Les modèles MEMORY.md, HANDOVER.md et PROJECT_INSTRUCTIONS.md sont à compléter : aucune mémoire serveur n'est extraite. La restauration n'écrit jamais dans les bases de ChatGPT/Codex et ne recrée pas leurs chats natifs. Le classement manuel est conservé dans l'archive et peut être exporté puis rechargé avec un fichier JSON de classement privé. Les identifiants sont hachés ; les conversations sans identifiant stable ne sont reconnues que si leur JSON brut est identique. Les doublons ambigus ne sont jamais affectés automatiquement. L'intégrité SHA-256 détecte les corruptions, pas la falsification malveillante d'un manifeste non signé.

## Tests

    py -3 -m unittest discover -s tests -v

Voir [documentation](docs/INDEX.md) et [passation](docs/HANDOVER.md).
