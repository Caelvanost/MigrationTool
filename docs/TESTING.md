# Tests

Commande : python -m unittest discover -s tests -v. Fixtures synthétiques : roundtrip, branches alternatives, HTML échappé, exclusions Codex, ZIP fragmenté, pièce jointe, traversée de chemin, intégrité, non-écrasement. À vérifier manuellement : Windows, sélection multiple, classement, aperçu, chemins Unicode et gros exports. Aucun test utilisateur réel ne doit être publié.

Workflow précédent a188e2b : runs push et pull_request signalés réussis par GitHub. Tests 0.2.0 ajoutés dans test_catalog.py : reclassement après réordonnancement, doublons, profil invalide, accents et branches, comparaison de snapshots, nom tronqué. Résultats du nouveau commit à vérifier dans Actions. L'interface Tkinter reste à tester manuellement sur Windows.

Tests v0.3.0 : résolution de projets avec conflit et priorité du nom, inventaire des références structurées, exclusions et export sélectif, modes incompatibles, métadonnées intégrées. Fixtures synthétiques uniquement.

Les workflows push et pull_request de 9fe0eb7 (v0.2.0) et eb33a49 (v0.3.0) sont réussis. Tests v0.4.0 : différentiel avec ajouts/retraits/modifications, mauvaise base, corruption, différentiel vide, reconstruction et non-écrasement ; profil portable, filtre projet vide, mode invalide et remplacement export. Résultats v0.4.0 à vérifier.

Les workflows push et pull_request de 59e2644 (v0.4.0) ont réussi. v0.5.0 : 8 tests supplémentaires (roundtrip ZIP, mauvais mot de passe, modification header/ciphertext/tag, troncature/ajout, non-écrasement, aléa et fichier vide, mot de passe court, lecture multi-blocs). CI installe requirements-crypto.txt. Résultats à vérifier. Pas d'audit cryptographique indépendant.

Les workflows push et pull_request de 772380c (v0.5.0) ont réussi. v0.6.0 : quatre tests de journal (lecture sans création, persistance/effacement, événement invalide, rétention). Nouveau workflow Windows : suite unitaire, compilation des deux EXE et roundtrip CLI compilé sur fixture synthétique. Résultats à vérifier. Checklist manuelle : lancer GUI EXE, parcourir les quatre onglets, sélectionner et exporter, vérifier la barre d'activité, activer/vider le journal, chiffrer/déchiffrer et restaurer. Aucun test GUI réel encore effectué.

Les workflows Tests et Windows build de 0ed1842 (v0.6.0) ont réussi, y compris le smoke test CLI. Retour utilisateur : sauvegarde Codex vérifiée mais mémoires en SQLite non capturées. v0.6.1 : cinq tests supplémentaires sur DB+WAL, exclusions/compteurs, refus des runtimes, corruption SQLite et bases inconnues. Résultats CI à vérifier. Pas d'accès aux bases réelles.

Les workflows Tests et Windows build de 37370be (v0.6.1) ont réussi (push et PR). v0.6.2 : nouveau test sur les deux bases sqlite/ avec WAL, inventaire structurel, exclusion logs/queue/auth et récupération de lignes synthétiques. CI à vérifier.

Les workflows Tests et Windows build de 1093ec5 (v0.6.2) ont réussi. v0.6.3 : trois tests supplémentaires (comptage compressé/non compressé, diagnostic sans valeurs/chemins avec clés étrangères et non-écrasement, refus d'une archive sans base). Résultats à vérifier. Aucun schéma réel détaillé ni contenu utilisateur intégré.

Les workflows Tests et Windows build de 5e91e29 (v0.6.3) ont réussi. v0.7.0 : trois tests synthétiques (roundtrip avec DB, association, mémoire, ordre, Zstandard, absence de compte/raisonnement, non-écrasement ; messages non reconnus ; nettoyage sur échec). CI installe requirements-codex.txt. Résultats à vérifier. Schémas confirmés, valeurs réelles non inspectées.

Les workflows Tests et Windows build de d558b25 (v0.7.0) ont réussi. v0.8.0 : quatre tests synthétiques sur associations, agrégats créateur, fichiers, mémoire et confidentialité, sources intactes/non-écrasement, base/colonne absente, refus du même ZIP et destination .codex. Résultats à vérifier. Recette réelle : sauvegarde avant, connexion manuelle, observation UI, capture après et comparaison.

Tests et build push de 4a48399 (v0.8.0) réussis. v0.8.1 : test synthétique des noms techniques, changements non listés, catalogues et absence de valeurs privées dans le rapport. CI à vérifier.

Dernier commit bf27480 (launch.bat) : Tests et Windows build push réussis. v0.9.0 : trois tests synthétiques (projets Codex, recherche accentuée dans rollout, export et nettoyage, ChatGPT, catalogue sans transcription). CI à vérifier. Recette GUI Windows requise.

Tests et Windows build push de 8d3568b (v0.9.0) réussis. v0.9.1 : trois tests synthétiques sur périmètre projet/catégorie, empreintes, non-écrasement et refus .codex, objectifs historiques, instructions et exclusion binaires, nettoyage après échec. CI à vérifier ; recette Windows nécessaire.

Tests et build push de afe5ce9 (v0.9.1) réussis. v0.9.1.1 : quatre tests synthétiques sur inventaire sans lecture de contenu, exclusion des magasins sensibles, packages, liens, rapport sans données privées et non-écrasement. CI et recette Windows à vérifier.
