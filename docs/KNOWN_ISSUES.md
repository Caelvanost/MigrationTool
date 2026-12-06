# Limites connues

- Les métadonnées des exports peuvent varier ; seuls les schémas reconnus sont pris en charge.
- Les projets sans nom explicite sont non classés ; classement persistant uniquement si l'utilisateur enregistre et recharge un fichier JSON. IDs absents : rapprochement par contenu brut identique ; IDs dupliqués : pas de rapprochement.
- Pièces jointes détectées heuristiquement à l'échelle du compte ; aucune garantie d'exhaustivité.
- Pas de mémoire serveur, de restauration native, d'incrémental ni de chiffrement.
- Les exclusions par nom ne détectent pas tous les secrets présents dans le contenu.
- JSON lu en mémoire ; limite 512 Mio par fichier, ZIP 50 Gio décompressés, manifeste 1 Mio.
- Les sources Codex doivent être fermées et stables ; pas de snapshot système.

- L'index plein texte est en mémoire et peut ralentir ou consommer beaucoup de RAM pour de gros exports ; aucun index disque automatique.
- Comparaison par chemin : les renommages apparaissent comme ajout/suppression ; ce n'est pas un mécanisme incrémental.
