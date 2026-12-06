# Architecture

migrationtool/core.py : parsing JSON et ZIP, branche active, exports, copie de fichiers, manifestes, vérification et restauration. migrationtool/gui.py : Tkinter, sélection/classement, travail en thread et retours via queue. migrationtool/__main__.py : CLI. tests/test_core.py : fixtures synthétiques. Le ZIP contient projects/<nom-hash>/conversations, documents/, codex/, account/ (optionnel), index.json, RESTORE.md et manifest.json. Les entrées sont vérifiées avant publication. Aucune base de données interne n'est modifiée.
