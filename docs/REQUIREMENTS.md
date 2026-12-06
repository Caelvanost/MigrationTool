# Exigences

R1 Importer ZIP/JSON officiel. R2 Inventorier et sélectionner les chats, classer manuellement. R3 Préserver JSON et produire Markdown/HTML. R4 Sauvegarder documents, mémoire et sessions locales Codex explicitement sélectionnés. R5 Vérifier et restaurer sans écraser les sources. R6 Fonctionner hors ligne, ne pas publier de données utilisateur. R7 Signaler les limites et omissions. R8 Fournir un index et des modèles de passation. Acceptation initiale : roundtrip sur fixtures, exclusions de secrets par nom, rejet des chemins dangereux et corruption.

R9 Réutiliser les affectations entre exports avec un fichier de classement portable. R10 Rechercher les termes dans toutes les branches de contenu sans distinction de casse/accents. R11 Comparer deux snapshots indépendants après vérification intégrale. R12 Ne jamais écraser une classification existante ni créer de cache permanent des messages.

R13 Résoudre les métadonnées de projet non ambiguës. R14 Inventorier les références structurées de fichiers et signaler absences et ambiguïtés. R15 Exporter uniquement les pièces jointes liées aux chats sélectionnés sans intégrer le compte entier.

R16 Créer un différentiel de deux snapshots vérifiés, reconstruire une archive complète et refuser une base incorrecte ou une charge altérée. R17 Réutiliser les paramètres de sauvegarde avec remplacement de l'export, contrôle du périmètre et non-écrasement.

R18 Chiffrer/authentifier les fichiers par phrase de passe avec sel et nonce aléatoires. R19 Refuser les conteneurs altérés, tronqués, mauvais mots de passe et destinations existantes. R20 Ne jamais enregistrer les mots de passe ni publier de clair non authentifié ; maintenir la lecture des ZIP ordinaires sans dépendance optionnelle.

R21 Fournir un build Windows x64 autonome GUI/CLI et vérifier le CLI compilé avec une fixture. R22 Regrouper les fonctions par onglets et signaler les traitements actifs. R23 Journal facultatif minimal, borné et effaçable, sans chemins, contenu ou secrets.

R24 Capturer les métadonnées et bases SQLite Codex reconnues sans modifier les sources, y compris les transactions WAL validées. R25 Distinguer les compteurs ChatGPT et Codex et fournir un inventaire ; refuser le dossier de runtimes utilisé à tort.

R26 Sauvegarder sqlite/codex.db et sqlite/codex-dev.db avec WAL et inventorier les tables des bases sauvegardées sans exporter séparément leurs lignes.

R27 Compter les fichiers de sessions JSONL et JSONL.ZST. R28 Produire un diagnostic des colonnes et relations SQLite depuis un ZIP vérifié, sans valeurs applicatives ni modification des sources.

R29 Produire un dossier documentaire à partir d'un ZIP Codex vérifié, avec projets, threads, mémoire, objectifs et transcriptions reconnues ; signaler formats non rendus, conserver les sources et refuser l'écrasement. R30 Lire JSONL.ZST en flux borné ; conserver les sources d'historique séparées.

R31 Guider la capture avant/après changement manuel de compte. R32 Comparer présence, empreintes et associations explicites, distinguer données indisponibles et absence. R33 Produire un rapport privé sans valeurs d'identité de compte ni contenu, sans modifier Codex.

R34 Identifier les différences des fichiers techniques reconnus et comparer les catalogues auxiliaires sans exposer de valeurs de réglages ou de noms de fichiers privés.

R35 Consulter les projets et documents d'un ZIP vérifié sans modifier les sources. R36 Rechercher titres et aperçus, distinguer catalogues et transcriptions, exporter un fichier sans écrasement. R37 Supprimer le cache documentaire à la fermeture normale ; signaler les limites et confidentialité.

R38 Générer un dossier de reprise limité à un projet et aux catégories choisies, avec provenance, empreintes, objectifs et omissions. R39 Fournir un prompt de reprise et copier explicitement celui-ci, sans exécuter de commandes ni modifier le dépôt. R40 Refuser l'écrasement et nettoyer une création échouée.

R41 Détecter les emplacements OpenAI/ChatGPT/Codex locaux et inventorier les formats candidats par métadonnées sans lire les contenus. R42 Exclure les magasins sensibles et liens ; détecter uniquement la présence des dossiers navigateurs. R43 Rapporter les limites, erreurs et compteurs sans noms privés ni identifiants.
