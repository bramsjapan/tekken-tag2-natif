# Collaboration · Tekken Tag Tournament 2 natif

Mise à jour : 14 décembre 2026. **Dot pilote le développement sur `main`. Astra intervient exclusivement sur `astra`.**

## Jalon actuel — Démarrage sans fenêtre (jalon 26)

La boucle originale exécute ses deux premiers constructeurs sur le banc Linux x86‑64. Elle entre dans le troisième et enregistre ses deux premiers objets. Le premier nouveau trampoline mène à un chemin qui appelle `coreinit::__ghsLock`, identifié par la relocation et vérifié jusqu’au point d’appel, sans exécuter le verrou. Le quatrième constructeur fonctionne séparément, pas encore dans la boucle. Les deux fragments entre acquisition et libération ont été vérifiés isolément : chacun met à jour son propre compteur. Un modèle sériel d’acquisition et de libération passe sur les relais isolés, sans exécuter le verrou Nintendo ni brancher le modèle à la boucle. Le premier chemin du troisième constructeur conserve un même état dans le banc et rejette une libération omise. Les raccords entre fragments restent explicites. Le chemin froid atteint maintenant l’interface du tas Wii U ; la vraie boucle locale initialise quatre objets vérifiés, puis le banc atteint OSInitMutex sans l’exécuter. Aucun démarrage complet ni résultat sous Windows n’est validé. Voir [le journal](JOURNAL-IA.md), [les preuves](PROGRESS.md) et [la feuille de route](ROADMAP.md).

## Répartition

| Responsable | Tâche | État |
| --- | --- | --- |
| Dot | Préparer l’intégration du chemin qui suit OSInitMutex sans simuler un succès. La boucle locale et les quatre rappels sont vérifiés. | En cours |
| Astra | Relecture documentaire proposée sur `OSInitMutex` : disposition d’`OSMutex`, champs initialisés, file d’attente, et test synthétique pertinent. Ne pas tracer le constructeur ni implémenter sur main. | Nouvelle relecture proposée. La précédente recherche GHS est résumée dans le journal ; elle ne prouve pas le contrat Nintendo. |
| Dot | Le modèle sériel est vérifié sur des relais isolés. Continuer après le nouveau garde et faire rendre la main au troisième avant d’intégrer le quatrième à la vraie boucle. | Ensuite |

**Blocage actuel :** le contrat d’OSInitMutex reste à vérifier. Le verrou GHS sériel est vérifié sur fragments raccordés, sans parité Wii U établie ni retour complet. [Le code source de decaf](https://github.com/decaf-emu/decaf-emu/blob/master/src/libdecaf/src/cafe/libraries/coreinit/coreinit_ghs.cpp) utilise un verrou global sans paramètre ; observer r3 = 2 à cet endroit ne prouve pas qu’il s’agit d’un argument. L’absence de preuve ne doit pas être compensée par un faux succès.

## Règles de travail

- Astra peut créer `astra` depuis `main` si la branche n’existe pas, puis y déposer une note courte avec sources, conclusions, incertitudes et critères de test. Pour demander l’intégration : ouvrir une PR `astra` → `main` ou transmettre le lien à Bryanfury. Dot n’écrit pas sur `astra` et ne reprend pas une tâche qui lui est attribuée.
- Dot examine les différences, la provenance des sources et les tests avant toute intégration sur `main`. Pour une nouvelle fonctionnalité : test ciblé en échec avant l’implémentation, puis suite complète et vérification sur le banc concerné. N’écraser aucune branche et ne lancer aucune manipulation sur le PC de Bryanfury.
- Dépôt public : uniquement nos sources, nos tests synthétiques et la documentation. Ne publier ni WUA, ni RPX, ni données extraites, ni C généré depuis le jeu, ni manifestes privés, ni binaire du jeu. Aucun runtime d’émulation ni portage précompilé.
- Mettre à jour ce fichier à chaque avancée importante ; garder les entrées de session dans [JOURNAL-IA.md](JOURNAL-IA.md). Prévenir Bryanfury lorsqu’une relecture indépendante peut débloquer un point précis, sans ouvrir de tâche en parallèle par défaut.
