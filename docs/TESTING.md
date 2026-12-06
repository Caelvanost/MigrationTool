# Tests

Commande : python -m unittest discover -s tests -v. Fixtures synthétiques : roundtrip, branches alternatives, HTML échappé, exclusions Codex, ZIP fragmenté, pièce jointe, traversée de chemin, intégrité, non-écrasement. À vérifier manuellement : Windows, sélection multiple, classement, aperçu, chemins Unicode et gros exports. Aucun test utilisateur réel ne doit être publié.

Workflow précédent a188e2b : runs push et pull_request signalés réussis par GitHub. Tests 0.2.0 ajoutés dans test_catalog.py : reclassement après réordonnancement, doublons, profil invalide, accents et branches, comparaison de snapshots, nom tronqué. Résultats du nouveau commit à vérifier dans Actions. L'interface Tkinter reste à tester manuellement sur Windows.

Tests v0.3.0 : résolution de projets avec conflit et priorité du nom, inventaire des références structurées, exclusions et export sélectif, modes incompatibles, métadonnées intégrées. Fixtures synthétiques uniquement.

Les workflows push et pull_request de 9fe0eb7 (v0.2.0) et eb33a49 (v0.3.0) sont réussis. Tests v0.4.0 : différentiel avec ajouts/retraits/modifications, mauvaise base, corruption, différentiel vide, reconstruction et non-écrasement ; profil portable, filtre projet vide, mode invalide et remplacement export. Résultats v0.4.0 à vérifier.
