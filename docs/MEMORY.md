# Mémoire du projet

Le besoin est de changer de compte ChatGPT en conservant l'ancien, sans perdre les connaissances et archives. Le partage de projets n'est pas adapté car l'utilisateur indique que les projets partagés ne sont pas affichés dans son application locale ChatGPT/Codex. L'outil doit rendre les données indépendantes du compte, sans promettre une réimportation native. Priorité Windows, interface graphique Python. Les dépôts de développement doivent conserver leurs instructions et mémoire en Markdown. Ne pas stocker de données personnelles dans ce dépôt public.

Depuis 0.2.0, l'utilisateur peut conserver ses classements dans un fichier portable distinct des exports. La comparaison d'archives aide à contrôler les évolutions sans introduire de chaîne de dépendances entre sauvegardes.

En 0.3.0, l'export sélectif permet d'éviter d'inclure le compte entier dans une sauvegarde de projet. Les formats inconnus ne sont pas devinés.

En 0.4.0, la sauvegarde différentielle conserve les modifications par rapport à une archive complète unique ; l'utilisateur doit conserver cette base. Les profils ne sont pas des tâches automatiques, ni des copies de conversations.

En 0.5.0, l'enveloppe chiffrée est facultative et indépendante du format de sauvegarde. Les sources en clair restent présentes ; aucune suppression automatique ou récupération de mot de passe.
