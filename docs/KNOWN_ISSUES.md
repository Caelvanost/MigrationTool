# Limites connues

- Les métadonnées des exports peuvent varier ; seuls les schémas reconnus sont pris en charge.
- Les projets sans nom explicite sont non classés ; classement GUI non persistant hors archive.
- Pièces jointes détectées heuristiquement à l'échelle du compte ; aucune garantie d'exhaustivité.
- Pas de mémoire serveur, de restauration native, d'incrémental ni de chiffrement.
- Les exclusions par nom ne détectent pas tous les secrets présents dans le contenu.
- JSON lu en mémoire ; limite 512 Mio par fichier, ZIP 50 Gio décompressés, manifeste 1 Mio.
- Les sources Codex doivent être fermées et stables ; pas de snapshot système.
