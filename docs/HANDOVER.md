# Passation

Lire AGENTS.md, STATUS.md, REQUIREMENTS.md et ARCHITECTURE.md. Le moteur core.py est indépendant de la GUI/CLI ; catalog.py gère profils et recherche. Le classement est sauvegardé explicitement ; les archives restent indépendantes, compare ne crée pas de delta. Vérifier les tests GitHub Actions v0.2.0, valider l'interface Windows et un export expurgé, puis étudier les pièces jointes et l'incrémental. Ne jamais manipuler les bases internes de l'application ni publier des données utilisateur.
