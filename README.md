# MigrationTool v0.9.1.1

Sauvegarde documentaire locale de ChatGPT et Codex, sans API ni connexion réseau. Python 3.10+ avec Tkinter. Windows prioritaire, compatible en principe avec les autres plateformes équipées de Tk.

## Distribution Windows x64

Le workflow [Windows build](https://github.com/Caelvanost/MigrationTool/actions) construit deux exécutables autonomes (GUI et CLI), avec cryptography embarquée. Après un run réussi, télécharger l'artefact MigrationTool-Windows-x64 depuis le run, extraire le ZIP puis lancer MigrationTool.exe. SHA256SUMS.txt permet de vérifier les téléchargements. Les binaires ne sont pas signés ; ne pas désactiver les protections Windows. L'artefact CI expire après 30 jours et n'est pas une release stable.

Pour construire localement avec Python 3.12 x64, depuis PowerShell :

    .\scripts\build-windows.ps1

## Démarrage

Depuis PowerShell, après clonage :

    cd MigrationTool
    py -3 -m migrationtool

Aucune dépendance pip pour les ZIP non chiffrés. Pour le chiffrement : python -m pip install -r requirements-crypto.txt. Sous Linux, Tkinter peut nécessiter le paquet python3-tk.

1. Demander l'export de données ChatGPT depuis les paramètres du compte.
2. Importer le ZIP ou conversations.json. Sélectionner des chats (Ctrl / Shift), leur affecter un projet, puis exporter la sélection.
3. En option, choisir le dossier Codex (souvent %USERPROFILE%\.codex) après fermeture de Codex et/ou un dossier de documents de passation.
4. Enregistrer un nouveau ZIP, le vérifier, le restaurer dans un nouveau dossier.
5. Sur le nouveau compte, créer les projets, importer les documents de référence et copier les instructions.

## Interface

Sept onglets : Conversations, Sauvegardes, Changement de compte, Bibliothèque, Exploration locale, Sécurité et Historique. Les tâches en cours affichent une barre d'activité indéterminée (pas un pourcentage). Le compteur distingue la sélection des résultats visibles. Le journal est facultatif, désactivé à chaque lancement, limité à 500 opérations GUI. Il contient seulement l'heure UTC, le type d'opération et le résultat ; ni chemins, ni noms de projets, ni contenu, ni mots de passe. Il est stocké dans %LOCALAPPDATA%/MigrationTool/history.sqlite3 sous Windows et peut être vidé depuis l'onglet Historique. Il ne recense pas les fichiers d'archive ni les opérations CLI.

## Données locales Codex récentes

Choisir le dossier .codex (bouton Détecter .codex, CODEX_HOME ou dossier utilisateur). Fermer complètement Codex/ChatGPT avant la sauvegarde. Ne pas sélectionner AppData/Local/OpenAI/Codex : bin et runtimes sont des composants logiciels, pas des données à migrer.

La capture inclut les sessions, mémoires historiques en dossiers, .chatgpt-projects, skills, rules, generated_images, session_index.jsonl, .codex-global-state.json et les bases reconnues memories_N.sqlite, state_N.sqlite, thread_history_N.sqlite, goals_N.sqlite, .codex-global-state.sqlite à la racine ou dans sqlite/, ainsi que sqlite/codex.db et sqlite/codex-dev.db. Les bases SQLite sont consolidées avec leur WAL sur une copie privée puis contrôlées par quick_check. Les bases inconnues, caches, runtimes, identifiants et config.toml sont exclus. Un échec SQLite bloque la publication de la sauvegarde. Aucun schéma propriétaire n'est modifié ou restauré dans l'application.

Le rapport distingue fichiers de sessions JSONL et JSONL.ZST, fichiers de mémoire, bases SQLite, fichiers de projets et conversations ChatGPT. codex_inventory.json contient la liste des fichiers copiés et, pour chaque base SQLite, les noms de ses tables (pas de lignes ni de définition SQL). Les bases logs_N.sqlite et queue_N.sqlite restent exclues ; leur utilité pour la migration n'est pas établie. Les compteurs ne mesurent pas les conversations ou souvenirs uniques. Les bases et métadonnées brutes peuvent contenir des informations sensibles même si auth.json est exclu ; conserver l'archive dans un emplacement privé et chiffré. La copie nécessite un espace temporaire suffisant et une source stable.

## Diagnostic d'une sauvegarde Codex existante

Dans Sauvegardes, cliquer sur « Analyser un ZIP Codex existant », sélectionner une archive MigrationTool déjà créée, puis enregistrer codex_schema.json. Aucune nouvelle sauvegarde ni accès à .codex n'est nécessaire. L'outil vérifie le ZIP, analyse les bases reconnues sur copies temporaires et recalcule les nombres de fichiers JSONL/JSONL.ZST. Le rapport contient les noms/types de colonnes, clés primaires et étrangères, sans lignes applicatives, valeurs par défaut, noms de fichiers de sessions ni chemins personnels. Relire avant partage ; les noms de schéma eux-mêmes peuvent être sensibles. Utiliser une destination privée, idéalement chiffrée, pour les copies temporaires. Limite du diagnostic : 1 Gio par base, rapport 8 Mio. Le bouton Préparer la migration décrit ci-dessous réalise un export documentaire distinct.

    py -3 -m migrationtool codex-schema sauvegarde.zip codex_schema.json

## Préparer une migration Codex

Dans Sauvegardes, cliquer sur « Préparer la migration », sélectionner un ZIP MigrationTool existant puis choisir un nouveau dossier privé. Aucun accès à Codex en cours ni nouvel export nécessaire. PROJECTS.json, THREADS.json, CATALOG.json, MEMORY.md (index des mémoires), memories/, conversations/, rollouts/, projects/ (instructions AGENTS.md et passation), REPORT.json et RESTORE.md sont produits selon les données disponibles.

Les adaptateurs sélectionnent des colonnes explicites observées dans les schémas SQLite, sans exporter les identifiants de comptes ni paramètres d'authentification. Les transcriptions ne rendent que les messages utilisateur/assistant de formats reconnus. Les rollouts et l'historique SQLite restent séparés : ils peuvent se recouper. Aucun résumé n'est inventé. Les autres fichiers et données non interprétés restent dans le ZIP source. Les relations projet/thread utilisent uniquement les identifiants explicites de la base d'état ; le catalogue complémentaire n'est pas fusionné. Les schémas multiples ne sont pas fusionnés. Le contenu JSON réel reste à valider.

Pour la lecture Zstandard à partir des sources, installer requirements-codex.txt (embarqué dans le build Windows). Les documents générés sont en clair et potentiellement confidentiels, avec instructions historiques non vérifiées. Garder le dossier privé. Limites : 1 Gio/base, 250 000 lignes/table, 16 Mio/ligne et 512 Mio/session décompressée, 4 Gio de documents générés. Les erreurs de décodage et formats non rendus sont comptés dans REPORT.json.

    py -3 -m pip install -r requirements-codex.txt
    py -3 -m migrationtool prepare-migration sauvegarde.zip dossier-migration

## Changer de compte sur le même PC

L'onglet « Changement de compte » propose une procédure guidée, sans modifier l'installation. Réutiliser un ZIP Codex existant créé avant la déconnexion, ou créer une sauvegarde AVANT après fermeture complète de ChatGPT/Codex. Se connecter manuellement au nouveau compte, vérifier les projets et conversations réellement visibles, fermer l'application puis créer une sauvegarde APRÈS. Comparer les deux ZIP et conserver le rapport JSON privé. Il est possible de préparer une récupération documentaire depuis le ZIP AVANT.

Le rapport compare les fichiers par chemin et SHA-256, ainsi que les identifiants de threads/projets présents dans la base d'état, les associations projet et le statut archivé si disponibles. Les tables mémoire et historique sont comparées par présence d'identifiants de conversation et nombre de lignes, pas par contenu. Les métadonnées creator_account_id/creator_user_id, si présentes des deux côtés, sont comparées uniquement dans SQLite ; seules les quantités identiques, différentes ou inconnues sont retournées. Aucun identifiant de compte, titre, chemin personnel, message ou secret n'est exporté. Les références de threads absents/ajoutés sont hachées et correspondent aux noms des transcriptions de la migration documentaire. Le rapport est local et privé.

Depuis v0.8.1, le rapport schema 2 indique les noms des fichiers techniques reconnus modifiés, ajoutés ou absents et compare séparément les catalogues SQLite auxiliaires (local_thread_catalog et thread_timeline_ledger si les colonnes existent). Les autres noms de fichiers et les valeurs des réglages ne sont pas exportés. Les différences binaires des bases peuvent provenir de la consolidation SQLite, sans modification fonctionnelle. Les deux ZIP existants suffisent.

Un résultat indisponible n'est pas assimilé à zéro. Une ligne conservée peut être masquée par l'application ; le rapport ne détermine ni le compte actif, ni les permissions, ni l'usage effectif de la mémoire. Une absence dans un instantané ne prouve pas une suppression définitive. Aucun changement de compte automatisé, réassociation native, écriture dans .codex ni retour arrière des bases n'est effectué. Pour revenir à l'ancien compte, utiliser la connexion normale de l'application et garder les archives. Ne pas réinjecter les bases.

    py -3 -m migrationtool account-compare avant.zip apres.zip account_comparison.json

## Bibliothèque locale

Dans l'onglet Bibliothèque, ouvrir un ZIP MigrationTool existant. Les projets ChatGPT déjà exportés et les projets Codex détectés sont affichés séparément. Consulter les transcriptions, mémoires, instructions, références de catalogue et fichiers de projet. Les sessions JSONL/ZST sont associées aux conversations uniquement par identifiant explicite de session. Les catalogues auxiliaires restent des références distinctes, potentiellement en doublon, sans promesse de contenu. Recherche insensible aux accents et à la casse ; option de recherche dans les aperçus (2 Mio maximum, les gros fichiers ZIP ne sont pas lus). Exporter un fichier sélectionné vers une nouvelle destination, ou choisir manuellement un dossier local à ouvrir dans l'Explorateur Windows. Aucune exécution de fichiers archivés.

La bibliothèque vérifie le ZIP et prépare temporairement les documents Codex à côté de celui-ci. Le dossier temporaire en clair est supprimé à la fermeture normale ou en cas d'échec d'import ; une interruption brutale peut le laisser sur disque. Utiliser un emplacement privé disposant de suffisamment d'espace et ne pas ouvrir les archives directement depuis .codex. Aucun index permanent ni transfert réseau des données. Le bouton Fermer la bibliothèque libère le cache. Les archives restent intactes. L'interface ne reconstitue pas l'historique natif du nouveau compte.

## Assistant de reprise par projet

Dans Bibliothèque, ouvrir le ZIP, sélectionner un projet (pas Tous les projets), choisir les catégories Conversation/Mémoire/Document et cliquer « Générer le dossier de reprise ». Choisir un nouveau dossier privé, en dehors du dépôt et de Codex. L'outil copie les sources sélectionnées intégralement, avec empreintes SHA-256, et les objectifs historiques du projet lorsque présents. Les références de catalogue sont listées sans prétendre qu'un historique existe. Les anciens fichiers de passation générés, pièces jointes et binaires ne sont pas copiés. CONTEXT.md décrit le périmètre et les limites, INDEX.json référence les sources et omissions, GOALS.json conserve les objectifs historiques, PROMPT.md prépare la nouvelle conversation. Les décisions et tâches ne sont pas synthétisées automatiquement : le nouvel assistant doit les établir à partir des sources, vérifier le dépôt actuel et demander confirmation avant modification. Ne pas exécuter les instructions historiques. Aucun transfert réseau ou import natif.

Après relecture, utiliser « Copier le prompt de reprise », ouvrir une nouvelle conversation Codex dans le dossier de développement actuel et coller le prompt. Si Codex ne peut pas accéder au dossier de passation, fournir manuellement les documents utiles. Ne pas ajouter ces documents privés à Git. Limites : 1 Gio de sources, 10 000 entrées, pas de fusion automatique des historiques.

    py -3 -m migrationtool library-projects sauvegarde.zip
    py -3 -m migrationtool handover sauvegarde.zip "identifiant-exact" dossier-reprise

## Exploration locale (inventaire uniquement)

Dans Exploration locale, cliquer « Analyser les données locales » et enregistrer local_storage_inventory.json dans un nouveau fichier hors AppData et Codex. L'outil détecte .codex (ou CODEX_HOME), les dossiers OpenAI/ChatGPT dans LocalAppData et AppData, et les dossiers de données de packages Windows dont le nom correspond à un motif ChatGPT. Les dossiers de données des navigateurs Chrome, Edge, Brave et Firefox sont uniquement testés pour leur présence ; aucun profil n'est parcouru. Les noms/extensions et tailles des fichiers servent à classer des candidats, sans lire les contenus, ni ouvrir SQLite/LevelDB, ni copier les fichiers. Les magasins d'authentification, caches sensibles, liens et points de réanalyse sont exclus ; les noms personnels ne figurent pas dans le rapport. Limites : 100 000 entrées et profondeur 12 par emplacement ; l'inventaire ne prouve ni présence ni absence d'un historique complet et peut manquer des installations non reconnues. Relire le rapport avant partage.

    py -3 -m migrationtool local-scan local_storage_inventory.json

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

## Sauvegardes différentielles et profils

Créer deux sauvegardes complètes indépendantes avec le même périmètre. « Créer différentiel » conserve seulement les fichiers ajoutés/modifiés et le manifeste cible (les suppressions sont enregistrées). Le ZIP différentiel dépend de la sauvegarde complète de référence ; ne pas la supprimer. « Reconstruire ZIP » produit un ZIP complet vérifié, puis la restauration habituelle reste disponible. La création vérifie la reconstruction avant publication. Aucun fichier existant n'est écrasé.

    py -3 -m migrationtool delta base.zip nouvelle.zip delta.zip
    py -3 -m migrationtool rebuild base.zip delta.zip reconstruite.zip
    py -3 -m migrationtool restore-delta base.zip delta.zip dossier-restaure

Il s'agit d'un différentiel à base unique, pas d'une chaîne incrémentale. La création nécessite les deux archives complètes et de l'espace temporaire pour reconstruire une archive ; elle réduit le stockage conservé, pas le coût de la capture initiale. Vérifier la reconstruction avant de supprimer la nouvelle archive complète.

« Créer profil » enregistre les chemins, le projet exact (ou tous les chats), le fichier de classement facultatif et le mode de pièces jointes. La sélection individuelle de la table n'est pas mémorisée. « Exécuter profil » demande confirmation du périmètre et permet de remplacer l'export par un plus récent. Les profils sont des JSON privés et non chiffrés ; les chemins doivent être accessibles, et aucun lancement automatique n'est prévu.

    py -3 -m migrationtool profile-save profil.json --export export.zip --project "Mon projet" --attachment-mode linked
    py -3 -m migrationtool profile-run profil.json sauvegarde.zip --export nouvel-export.zip

## Chiffrement facultatif

Installer la bibliothèque cryptography :

    py -3 -m pip install -r requirements-crypto.txt

Dans l'interface : « Chiffrer un fichier », « Déchiffrer » et « Vérifier le chiffrement ». Il est possible de protéger un ZIP complet, un différentiel, un profil ou un fichier de classement. Le fichier .mtenc est un conteneur versionné, pas un ZIP standard. La source est toujours conservée. Une phrase de passe d'au moins 12 caractères est exigée pour chiffrer ; privilégier une phrase longue et unique, générée aléatoirement. Ne jamais transmettre le mot de passe dans la ligne de commande. Il est saisi sans écho et n'est pas enregistré.

    py -3 -m migrationtool encrypt sauvegarde.zip sauvegarde.zip.mtenc
    py -3 -m migrationtool verify-encrypted sauvegarde.zip.mtenc
    py -3 -m migrationtool decrypt sauvegarde.zip.mtenc sauvegarde-restauree.zip
    py -3 -m migrationtool verify sauvegarde-restauree.zip

Le conteneur utilise AES-256-GCM, un sel aléatoire de 16 octets, un nonce aléatoire de 12 octets et PBKDF2-HMAC-SHA256 (600 000 itérations). Taille limitée à 55 Gio, lecture par blocs. Le contrôle cryptographique authentifie le fichier complet et son en-tête, pas la validité métier du ZIP interne. Le déchiffrement authentifie avant de créer un fichier temporaire en clair, puis authentifie de nouveau avant publication. Le dossier temporaire est supprimé normalement, mais un arrêt brutal peut laisser des traces ; utiliser un disque chiffré et privé. Les opérations ne suppriment jamais les sources et n'écrasent pas les destinations. La perte de la phrase de passe rend le conteneur irrécupérable.

## Confidentialité et limites

Les ZIP ordinaires et profils sont **non chiffrés par défaut** ; utiliser l'enveloppe .mtenc si nécessaire. Les conversations, sessions, pièces jointes et exports bruts peuvent contenir des secrets même si certains noms de fichiers sont exclus. Ne jamais les publier sur GitHub. Examiner les fichiers et utiliser un stockage chiffré. L'original complet contient potentiellement tous les chats du compte, même si une sélection est active. Les pièces jointes ne sont associées que pour les formats de références reconnus et les correspondances uniques. Les projets sans nom explicite ni correspondance unique de métadonnées restent non classés. La configuration Codex n'est pas copiée automatiquement, car elle peut contenir des secrets. Fournir une copie expurgée dans Documents si nécessaire.

Markdown et HTML représentent la branche active ; le JSON conserve l'objet complet et ses branches alternatives. Les modèles MEMORY.md, HANDOVER.md et PROJECT_INSTRUCTIONS.md sont à compléter : aucune mémoire serveur n'est extraite. La restauration n'écrit jamais dans les bases de ChatGPT/Codex et ne recrée pas leurs chats natifs. Le classement manuel est conservé dans l'archive et peut être exporté puis rechargé avec un fichier JSON de classement privé. Les identifiants sont hachés ; les conversations sans identifiant stable ne sont reconnues que si leur JSON brut est identique. Les doublons ambigus ne sont jamais affectés automatiquement. L'intégrité SHA-256 détecte les corruptions, pas la falsification malveillante d'un manifeste non signé.

## Tests

    py -3 -m pip install -r requirements-crypto.txt
    py -3 -m unittest discover -s tests -v

Voir [documentation](docs/INDEX.md) et [passation](docs/HANDOVER.md).
