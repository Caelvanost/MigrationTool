# Développement

Python 3.10+ et Tkinter. Depuis la racine : python -m migrationtool ; python -m unittest discover -s tests -v. Moteur sans dépendance tierce ; installer python -m pip install -r requirements-crypto.txt pour le chiffrement et la suite de tests complète. Sur Linux, installer python3-tk si nécessaire. Développer sur une branche dédiée et examiner le diff avant intégration.

Build Windows x64 : utiliser Python 3.12 x64, exécuter scripts/build-windows.ps1 depuis PowerShell. Les dépendances de build sont dans requirements-build.txt ; deux exécutables et SHA256SUMS.txt sont produits dans dist/. Le workflow Windows build publie l'artefact pour 30 jours. Aucun binaire n'est commité.

Pour la lecture des rollouts Zstandard et les tests associés, installer requirements-codex.txt ; intégré au build Windows.
