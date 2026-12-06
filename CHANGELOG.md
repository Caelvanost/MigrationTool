# Changelog

## 0.9.1.1
- Inventaire local des emplacements OpenAI/ChatGPT et Codex, détection de candidats par métadonnées uniquement.
- Présence des dossiers navigateurs sans parcours des profils ; exclusion des magasins sensibles, liens et points de réanalyse.
- Rapport expurgé, GUI et CLI local-scan, quatre tests synthétiques.

## 0.9.1
- Assistant de reprise par projet : catégories de sources sélectionnables, copie intégrale, index SHA-256, objectifs historiques et contexte.
- Prompt de reprise et copie explicite dans le presse-papiers ; CLI library-projects et handover.
- Aucun résumé inventé, aucun import natif ; trois tests synthétiques.

## 0.9.0
- Bibliothèque locale de projets à partir des ZIP vérifiés : ChatGPT et Codex, recherche, aperçu et export de fichiers.
- Association explicite des rollouts rendus ; catalogues auxiliaires distincts des conversations lisibles.
- Cache documentaire temporaire supprimé à la fermeture normale ; tests synthétiques.

## 0.8.1
- Diagnostic détaillé des différences de fichiers techniques reconnus et des catalogues auxiliaires.
- Rapport schema 2 ; aucune lecture des valeurs de réglages ni modification des sources.
- Test synthétique de confidentialité et de comparaison des catalogues.

## 0.8.0
- Onglet Changement de compte : capture avant/après, comparaison et accès à la récupération documentaire.
- Diagnostic des fichiers, catalogues, associations explicites et présence des lignes mémoire/historique ; aucune modification des identités.
- Rapport local sans identifiants de compte, ni messages ; quatre tests synthétiques.

## 0.7.0
- Préparation documentaire Codex depuis ZIP existant : projets, threads, mémoires, objectifs et catalogue.
- Transcriptions partielles SQLite et rollouts JSONL/Zstandard séparées ; instructions AGENTS.md existantes et passation.
- Rapport de couverture, limites explicites, GUI/CLI et tests synthétiques.

## 0.6.3
- Comptage corrigé des sessions .jsonl.zst déjà copiées dans les archives.
- Diagnostic structurel SQLite directement depuis un ZIP vérifié : colonnes, types, clés, sans valeurs applicatives.
- Recalcul des compteurs de sessions sur anciennes archives, GUI/CLI et trois tests synthétiques.

## 0.6.2
- Prise en charge de sqlite/codex.db et sqlite/codex-dev.db avec consolidation WAL.
- Inventaire des noms de tables SQLite sur les copies privées, sans export séparé du contenu.
- Test de non-régression des deux bases supplémentaires et de leurs WAL.

## 0.6.1
- Capture de métadonnées et bases SQLite Codex reconnues avec consolidation du WAL sur copie privée.
- Compteurs Codex distincts, inventaire et détection du dossier .codex.
- Refus du dossier de runtimes AppData/OpenAI/Codex ; nouveaux tests synthétiques.

## 0.6.0
- Interface à quatre onglets, compteur de sélection et barre d'activité.
- Journal d'opérations GUI opt-in, sans chemins ni contenu.
- Build Windows x64 GUI et CLI PyInstaller, smoke test CLI et artefact CI avec SHA-256.

## 0.5.0
- Enveloppe .mtenc AES-256-GCM facultative, phrase de passe et dérivation PBKDF2.
- Chiffrement, vérification et déchiffrement GUI/CLI ; sources conservées.
- Contrôle avant publication, gestion des fichiers altérés, tests synthétiques.

## 0.4.0
- Profils de sauvegarde JSON, réutilisation et remplacement de l'export.
- Différentiels à base unique, reconstruction et restauration vérifiées.
- GUI et CLI, nouveaux tests synthétiques.

## 0.3.0
- Résolution prudente des projets par métadonnées explicites.
- Inventaire des références de pièces jointes et états de rapprochement.
- Export sélectif des pièces jointes liées, sans export complet du compte.
- Plafond de manifeste porté à 32 Mio ; nouveaux tests synthétiques.

## 0.2.0
- Classement JSON portable réutilisable entre exports, rapprochement par ID stable ou empreinte du contenu.
- Recherche plein texte dans toutes les branches, insensible à la casse et aux accents.
- Comparaison de deux archives vérifiées, disponible en GUI et CLI.
- Protection contre la fermeture de la fenêtre pendant une opération ; corrections de cas limites.
- Tests synthétiques supplémentaires.

## 0.1.0 — MVP
- Import ZIP/JSON, inventaire, classement manuel et aperçu.
- Export JSON brut, Markdown, HTML, index et manifestes.
- Copie optionnelle des sessions et mémoires Codex et documents locaux.
- Vérification SHA-256 et restauration non destructive.
- GUI Tkinter et CLI, tests synthétiques et documentation.
