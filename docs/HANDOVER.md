# Passation

Lire AGENTS.md, STATUS.md, REQUIREMENTS.md et ARCHITECTURE.md. core.py : archives ; codex_backup.py : capture Codex, snapshots WAL et inventaire des tables ; catalog.py : classement ; export_metadata.py : métadonnées ; differential.py : différentiels ; backup_profiles.py : profils ; encryption.py : MTENC001 ; history.py : journal. Vérifier CI v0.6.2, tester sur l'installation utilisateur ; utiliser uniquement l'inventaire structurel expurgé pour établir les futurs adaptateurs documentaires. Ne jamais publier les données utilisateur ni réinjecter les bases dans Codex.
