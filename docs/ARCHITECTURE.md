# Architecture

migrationtool/core.py : parsing JSON et ZIP, branche active, exports, copie de fichiers, manifestes, vérification et restauration. migrationtool/gui.py : Tkinter, sélection/classement, travail en thread et retours via queue. migrationtool/__main__.py : CLI. tests/test_core.py : fixtures synthétiques. Le ZIP contient projects/<nom-hash>/conversations, documents/, codex/, account/ (optionnel), index.json, RESTORE.md et manifest.json. Les entrées sont vérifiées avant publication. Aucune base de données interne n'est modifiée.

 migrationtool/catalog.py : identités de classification stables à partir des IDs officiels hachés, sinon empreinte du JSON canonique, profils JSON explicites et recherche normalisée. L'index plein texte GUI reste en RAM. core.compare_backups vérifie les deux archives avant comparaison de leurs inventaires de fichiers.

export_metadata.py : résolution de métadonnées et références structurées, rapprochement par nom/ID. core.inspect_export fournit le rapport ; create_backup(..., linked_source=...) copie les fichiers uniques dans linked_attachments/ et écrit un index privé. Mode exclusif des options de compte entier.

 differential.py : delta.json (format, empreinte base, manifeste cible, fichiers modifiés et retirés), payload/ ; reconstruction de ZIP schema 1 par vérification des tailles et SHA-256. backup_profiles.py : validation JSON, chargement des options et orchestration du moteur core. Aucune chaîne de deltas ni tâche planifiée.

 encryption.py : enveloppe binaire MTENC001, header big endian (magic 8, sel 16, nonce 12, taille uint64), ciphertext de longueur égale au clair, tag 16. Header AAD. KDF fixe par version. Déchiffrement à deux passes, fichier temporaire puis publication exclusive. Les ZIP ordinaires restent inchangés.

 history.py : SQLite local, liste blanche d'opérations, résultat booléen et horodatage, rétention 500. GUI : quatre onglets, worker unique, barre d'activité. windows_gui.py/windows_cli.py : points d'entrée absolus pour PyInstaller ; scripts/build-windows.ps1 et workflow windows-build.yml assurent compilation, smoke test CLI et artefacts SHA-256.

 codex_backup.py : capture sur liste blanche des répertoires et métadonnées, snapshots SQLite (copie privée DB+WAL, contrôles de stabilité, backup SQLite, quick_check). Le manifeste schema 1 peut contenir codex (compteurs), codex_inventory.json contient les chemins archivés. Pas de migration native ni interprétation des schémas SQLite.

 v0.6.2 : liste blanche exacte pour sqlite/codex.db et sqlite/codex-dev.db ; table_inventory lit sqlite_master en lecture seule sur le snapshot consolidé, ajoute databases (path, tables) dans codex_inventory.json. Aucun export de lignes distinct ni déduction de rôle.

 v0.6.3 : codex_schema.py vérifie le ZIP et analyse exclusivement les bases reconnues, une copie temporaire à la fois, SQLite immutable mode=ro. Le rapport ne contient que les structures et compteurs recalculés. capture_codex compte les extensions .jsonl et .jsonl.zst.

 v0.7.0 : codex_portable.py sélectionne les colonnes connues de snapshots SQLite sur copies privées, rend les messages visibles reconnus, lit les rollouts avec zstandard facultatif et produit un dossier privé indépendant. PROJECTS/THREADS/CATALOG, index mémoire, transcriptions séparées, instructions et rapport. Pas de fusion des catalogues ou de réinjection.

 v0.8.0 : account_migration.py compare deux ZIP vérifiés, copies SQLite privées attachées en lecture seule, ensembles d'IDs explicites, agrégats SQL des métadonnées de créateur lorsque les colonnes existent. Aucun identifiant de compte ne sort de SQL. Rapport JSON de compteurs et références de threads SHA-256 ; GUI dédiée et CLI account-compare.

 v0.8.1 : diagnostic schema 2, liste blanche de noms techniques, comparaison de local_thread_catalog/thread_timeline_ledger par thread_id sur copies SQLite. Aucun contenu de réglage inspecté.

 v0.9.0 : project_library.py indexe les entrées ChatGPT du ZIP et les documents Codex générés par codex_portable.py en cache temporaire ; library_gui.py présente projets et entrées, recherche via worker et aperçu borné. Les catalogues restent distincts. Export d'un fichier vérifié, ouverture manuelle d'un dossier local.

 v0.9.1 : handover.py assemble les sources d'un projet via ProjectLibrary.export, génère CONTEXT.md, INDEX.json, GOALS.json et PROMPT.md ; export exclusif, empreintes et nettoyage sur échec. La bibliothèque expose les objectifs historiques par projet. GUI et CLI.

 v0.9.1.1 : local_scan.py découvre des racines fixes et packages ChatGPT, inventorie uniquement métadonnées de fichiers en lecture seule et agrège par extension. Aucun contenu ni base ouverte ; présence navigateur seule. GUI et CLI.
