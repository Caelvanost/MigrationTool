# Décisions

- ADR-001 acceptée : bibliothèque standard Python et Tkinter pour limiter les dépendances.
- ADR-002 acceptée : ZIP portable et SHA-256, aucune réinjection propriétaire.
- ADR-003 acceptée : JSON brut complet ; Markdown et HTML de la branche active.
- ADR-004 acceptée : classement explicite uniquement ; aucune association conjecturale de fichiers.
- ADR-005 acceptée : dossiers Codex autorisés explicitement, config.toml exclu par défaut.
- ADR-006 acceptée : dépôt public limité au code, à la documentation et aux fixtures fictives.

- ADR-007 acceptée : classement exportable explicitement en JSON, identifiants stables hachés, pas de rapprochement automatique des doublons.
- ADR-008 acceptée : index plein texte en mémoire, incluant les branches alternatives ; comparaison de snapshots autonomes avant toute implémentation incrémentale.

- ADR-009 : résolution de project_id uniquement sur métadonnées explicites uniques ; priorité au nom direct.
- ADR-010 : mode sélectif indépendant de l'original complet ; correspondances uniques seulement, index et avertissements.
- ADR-011 : plafond du manifeste porté à 32 Mio, format schema 1 inchangé.

- ADR-012 : différentiel à base unique plutôt que chaîne incrémentale ; manifeste cible et empreinte canonique du manifeste de base, reconstruction vérifiée avant publication.
- ADR-013 : profils JSON explicites sans exécution automatique, réutilisables avec remplacement de l'export ; ne pas enregistrer de secrets ni de messages.

- ADR-014 : cryptography facultative, AES-256-GCM avec PBKDF2-HMAC-SHA256 (600 000 itérations), format MTENC001 et en-tête authentifié. Pas de primitive cryptographique réimplémentée ni de secret en arguments CLI.
- ADR-015 : authentifier avant écriture du clair, puis revérifier avant publication exclusive ; conserver toutes les sources. Chiffrement comme enveloppe indépendante du moteur ZIP.

- ADR-016 : PyInstaller onefile Windows x64, deux points d'entrée GUI et CLI, build CI avec tests et SHA-256 ; pas de signature ni de release automatique.
- ADR-017 : journal SQLite minimal opt-in à chaque session, 500 entrées, aucune donnée utilisateur descriptive. Barre d'activité indéterminée plutôt qu'un pourcentage fictif.

- ADR-018 : suite au retour de test Windows, sauvegarder les bases Codex reconnues via copie DB+WAL privée puis API SQLite backup et quick_check ; jamais ouvrir la base source via SQLite. Échec de capture connu = pas d'archive publiée. Pas de capture des bases inconnues ni des runtimes.

- ADR-019 : inclure les deux noms de bases observés dans sqlite/ ; conserver logs_N et queue_N hors périmètre faute de besoin confirmé. Inventorier uniquement les noms de tables sur les snapshots, sans interroger les lignes applicatives.

- ADR-020 : compter les rollouts .jsonl.zst au même titre que les JSONL, sans prétendre au nombre de conversations uniques. Diagnostic de schéma sur archives existantes, pas de réexport requis ; exclure valeurs, expressions par défaut, noms de fichiers de sessions et chemins personnels.

- ADR-021 : export documentaire explicite à partir du ZIP vérifié ; liste blanche de colonnes, relations projet/thread explicites, aucune valeur d'authentification ou export de réglages. Ne pas fusionner rollouts et projection SQLite ni inventer de résumé ; préserver les originaux. Décompression Zstandard facultative et bornée.

- ADR-022 : prioriser le changement de compte sur une installation existante. Comparaison non destructive de deux instantanés, aucune réassociation ni modification de permissions. Comparer les champs créateur uniquement par égalité SQL et agrégats, sans lire les valeurs dans Python. La visibilité et le compte actif restent indéterminés.

- ADR-023 : le retour réel montre que les fichiers et catalogues peuvent persister alors que l'interface ne les affiche plus. Affiner le diagnostic par noms techniques autorisés et catalogues auxiliaires ; ne jamais déduire une autorisation d'accès à partir de la présence locale.

- ADR-024 : bibliothèque indépendante du compte à partir des ZIP, cache temporaire privé et non persistant, associations de sessions par ID explicite uniquement. Catalogues distincts des historiques. Ne jamais lancer automatiquement un fichier archivé ou suivre un chemin de travail archivé.

- ADR-025 : passation déterministe par projet, catégories explicites, sources intégrales et empreintes ; objectifs historiques non assimilés à des tâches actuelles. Pas de synthèse IA automatique, pas de fichier AGENTS.md actif dans le dossier de reprise. Prompt demandant audit en lecture seule et validation des actions. Aucun import natif.

- ADR-026 : prioriser l'exhaustivité avant migration sélective. Scanner local en deux phases : inventaire métadonnées uniquement ; extraction ultérieure limitée aux formats et sources légitimes confirmés. Ne jamais parcourir les profils de navigateur ou magasins de connexion, ni copier leur contenu. Rapport sans chemins personnels.
