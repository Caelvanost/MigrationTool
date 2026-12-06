# Mémoire du projet

Le besoin est de changer de compte ChatGPT en conservant l'ancien, sans perdre les connaissances et archives. Le partage de projets n'est pas adapté car l'utilisateur indique que les projets partagés ne sont pas affichés dans son application locale ChatGPT/Codex. L'outil doit rendre les données indépendantes du compte, sans promettre une réimportation native. Priorité Windows, interface graphique Python. Les dépôts de développement doivent conserver leurs instructions et mémoire en Markdown. Ne pas stocker de données personnelles dans ce dépôt public.

Depuis 0.2.0, l'utilisateur peut conserver ses classements dans un fichier portable distinct des exports. La comparaison d'archives aide à contrôler les évolutions sans introduire de chaîne de dépendances entre sauvegardes.

En 0.3.0, l'export sélectif permet d'éviter d'inclure le compte entier dans une sauvegarde de projet. Les formats inconnus ne sont pas devinés.

En 0.4.0, la sauvegarde différentielle conserve les modifications par rapport à une archive complète unique ; l'utilisateur doit conserver cette base. Les profils ne sont pas des tâches automatiques, ni des copies de conversations.

En 0.5.0, l'enveloppe chiffrée est facultative et indépendante du format de sauvegarde. Les sources en clair restent présentes ; aucune suppression automatique ou récupération de mot de passe.

En 0.6.0, l'objectif est de distribuer une application Windows autonome. Le journal local est facultatif et limité à des métadonnées opérationnelles, sans chemins ni contenu. Les artefacts de CI ne constituent pas une release stable.

Retour utilisateur Windows : le dossier .codex contient sessions, archived_sessions, .chatgpt-projects, sqlite, skills, rules, generated_images, session_index.jsonl et des bases memories_N/state_N/thread_history_N/goals_N ainsi que .codex-global-state. AppData/Local/OpenAI/Codex contient bin et runtimes. Le dossier Roaming correspondant n'existe pas sur cette installation. Aucun contenu de base inspecté. Le correctif v0.6.1 vise ces formats observés sans prétendre à une restauration native.

Un inventaire complémentaire de l'installation Windows a montré sqlite/codex.db et sqlite/codex-dev.db avec WAL ; ces noms sont pris en charge en v0.6.2. Les dossiers de projets contiennent une structure de métadonnées mais aucun schéma ou contenu réel n'a été inspecté. Les identifiants de projets ne sont pas enregistrés dans le dépôt.

Un test Windows a confirmé que les rollouts locaux peuvent porter l'extension .jsonl.zst ; ils étaient sauvegardés mais mal comptés. Tables observées pertinentes (noms génériques uniquement) : stage1_outputs, projects, project_roots, threads, thread_items, thread_turns et local_thread_catalog. Le schéma des colonnes reste à confirmer ; aucun identifiant, fichier ou contenu réel conservé dans le dépôt.

Le rapport structurel a confirmé les colonnes stage1_outputs.raw_memory/rollout_summary, projects.id/name, threads.id/project_id, thread_items.item_json/rollout_ordinal, thread_goals.objective/status. Les adaptateurs utilisent ces structures génériques ; aucune valeur réelle, identifiant de compte ou chemin utilisateur dans le dépôt. Le format interne des payloads doit encore être validé.

L'utilisateur privilégie le changement de compte sur le même PC et la même installation. Le mode v0.8.0 compare les instantanés avant/après plutôt que de déplacer les fichiers ou modifier les identités. Le partage de projet n'est pas adapté à son interface locale. Les droits et la visibilité restent à vérifier dans l'application.

La recette de changement de compte a montré que les fichiers de sessions et de projets peuvent rester intacts sans être affichés dans le nouveau compte. Les champs créateur n'ont pas fourni de comparaison exploitable. Aucune valeur réelle ni identifiant utilisateur enregistré dans le dépôt.

Le retour au compte d'origine a restauré la visibilité de l'organisation sans changement des fichiers de sessions. La bibliothèque indépendante est prioritaire. launch.bat est fourni par l'utilisateur dans la branche et conservé sans modification.

L'assistant de reprise v0.9.1 fournit un dossier documentaire par projet et un prompt à coller manuellement dans une nouvelle conversation. Pas de synthèse automatique ni transfert natif ; le nouvel assistant doit vérifier les sources et l'état du dépôt.

L'utilisateur constate que l'archive Codex ne couvre pas tous les projets du compte et attend l'export officiel. Priorité : inventaire des sources locales et consolidation, sans collecte des identifiants ni exploration des profils navigateurs. Aucun contenu réel n'a été publié.
