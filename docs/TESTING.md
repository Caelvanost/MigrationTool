# Tests

Commande : python -m unittest discover -s tests -v. Fixtures synthétiques : roundtrip, branches alternatives, HTML échappé, exclusions Codex, ZIP fragmenté, pièce jointe, traversée de chemin, intégrité, non-écrasement. À vérifier manuellement : Windows, sélection multiple, classement, aperçu, chemins Unicode et gros exports. Aucun test utilisateur réel ne doit être publié.

Workflow précédent a188e2b : runs push et pull_request signalés réussis par GitHub. Tests 0.2.0 ajoutés dans test_catalog.py : reclassement après réordonnancement, doublons, profil invalide, accents et branches, comparaison de snapshots, nom tronqué. Résultats du nouveau commit à vérifier dans Actions. L'interface Tkinter reste à tester manuellement sur Windows.

Tests v0.3.0 : résolution de projets avec conflit et priorité du nom, inventaire des références structurées, exclusions et export sélectif, modes incompatibles, métadonnées intégrées. Fixtures synthétiques uniquement.
