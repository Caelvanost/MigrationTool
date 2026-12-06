# Limites connues

- Les métadonnées des exports peuvent varier ; seuls les schémas reconnus sont pris en charge.
- Les projets sans nom explicite ou correspondance unique de métadonnées sont non classés ; classement persistant uniquement si l'utilisateur enregistre et recharge un fichier JSON. IDs absents : rapprochement par contenu brut identique ; IDs dupliqués : pas de rapprochement.
- Pièces jointes : seuls les IDs structurés et conventions de nom reconnues permettent un rapprochement ; les ambiguïtés et absences ne sont pas copiées en mode sélectif. Adaptateurs non validés sur un export réel.
- Pas de mémoire serveur ni de restauration native. Le chiffrement est facultatif et séparé de la création des ZIP. Le différentiel exige une base complète et un snapshot cible complet à la création ; pas d'incrémental direct.
- Les exclusions par nom ne détectent pas tous les secrets présents dans le contenu.
- JSON lu en mémoire ; limite 512 Mio par fichier, ZIP 50 Gio décompressés, manifeste 32 Mio (versions antérieures limitées à 1 Mio).
- Les sources Codex doivent être fermées et stables ; pas de snapshot système.

- L'index plein texte est en mémoire et peut ralentir ou consommer beaucoup de RAM pour de gros exports ; aucun index disque automatique.
- Comparaison par chemin : les renommages apparaissent comme ajout/suppression ; ce n'est pas un mécanisme incrémental.

- Profils : chemins locaux privés, projet exact ou tous les chats ; pas de sélection individuelle persistante ni de planification.
- Reconstruction différentielle : espace temporaire suffisant requis, conserver impérativement la base complète. Vérifier avant toute suppression.

- Le conteneur .mtenc nécessite cryptography et MigrationTool ; format non audité indépendamment. Mot de passe perdu = données irrécupérables. Limite 55 Gio.
- Les ZIP sources, profils et fichiers déchiffrés restent en clair ; pas d'effacement sécurisé. Une interruption brutale peut laisser des fichiers temporaires. Préférer un volume chiffré. La vérification cryptographique ne valide pas la structure ZIP.

- L'historique GUI est un journal minimal, pas un catalogue de sauvegardes. Les entrées SQLite ne sont pas chiffrées ; effacer le journal ne constitue pas un effacement sécurisé. Pas de pourcentage de progression ni d'annulation d'une tâche en cours.
- Exécutables Windows x64 non signés, artefacts CI temporaires. Test de lancement GUI manuel requis ; smoke test automatisé CLI uniquement.

- Les bases et métadonnées Codex peuvent contenir des données sensibles ; pas d'expurgation du contenu. Dossiers et bases inconnus non copiés. Les compteurs portent sur les fichiers, non sur les lignes SQLite ni conversations uniques. Fermer l'application : contrôle de stabilité par taille/mtime/inode, pas de snapshot atomique global. Le rôle exact des bases propriétaires n'est pas confirmé.

- L'inventaire des tables est structurel seulement ; pas de décompte de souvenirs ni de correspondance projet/session déduite. Les noms de tables et chemins restent privés. logs_N.sqlite et queue_N.sqlite ne sont pas capturées.

- Les archives antérieures comptent incorrectement les .jsonl.zst dans autres fichiers ; le diagnostic recalcule les compteurs sans modifier le ZIP. Les fichiers sont copiés mais pas encore décompressés en transcriptions. Le rapport structurel ne prouve ni contenu disponible ni associations effectives. Limite 1 Gio par base et 8 Mio par rapport ; copies temporaires en clair, noms de schémas à relire avant partage.

- Export documentaire v0.7.0 : formats de payload testés seulement sur fixtures, pas de garantie d'exhaustivité. Les rollouts et SQLite peuvent se recouper. Les messages outils, reasoning, temps réel et ledger ne sont pas convertis ; les données originales restent dans ZIP. Pas de copie automatique des documents projet hors AGENTS.md ; pas de réinjection native. Limites documentées dans README. Ne pas exécuter les instructions historiques automatiquement.

- Diagnostic de compte : ne mesure pas la visibilité de l'interface ni le compte actif. Comparaisons par chemin/ID, non par contenu de mémoire ; un déplacement apparaît comme retrait/ajout. Colonnes créateur facultatives, aucune déduction d'autorisation. Les rapports restent privés ; aucune restauration native ni rollback des bases. Instantanés non atomiques : fermer Codex avant capture.

- Les différences SHA-256 des fichiers SQLite consolidés ne prouvent pas un changement logique. Les catalogues auxiliaires peuvent être incomplets et ne représentent pas nécessairement les éléments visibles dans l'application.

- Bibliothèque v0.9.0 : historique partiel, entrées auxiliaires en doublon possibles, recherche limitée aux aperçus 2 Mio (pas de recherche dans gros fichiers ZIP ni binaires). Cache temporaire en clair adjacent au ZIP, susceptible de subsister après arrêt brutal. Pas de gestion multi-archives simultanée, ni de réinjection native. Ouverture manuelle du dossier Windows uniquement.

- v0.9.1 : la passation ne synthétise pas les décisions, contradictions ou tâches actuelles. Le contenu disponible dépend de la couverture de l'extraction. Les objectifs historiques ne sont pas validés. Les sources sont en clair, les binaires exclus, et le prompt contient le chemin local à relire avant envoi.

- Scanner : extensions/noms seulement, pas de preuve du format ou du contenu, emplacements candidats non exhaustifs, erreurs possibles sur chemins protégés, limites de profondeur et d'entrées. Profils navigateurs et caches sensibles volontairement exclus. Aucun transfert de compte.
