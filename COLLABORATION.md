# Collaboration · Tekken Tag Tournament 2 natif

Mise à jour : 14 décembre 2026. **Dot pilote le développement sur `main`. Astra intervient exclusivement sur `astra`.**

## Jalon actuel — Démarrage sans fenêtre (jalon 25)

La boucle originale exécute ses deux premiers constructeurs sur le banc Linux x86‑64. Elle entre dans le troisième et enregistre ses deux premiers objets. Le premier nouveau trampoline mène à un chemin qui appelle `coreinit::__ghsLock`, identifié par la relocation et vérifié jusqu’au point d’appel, sans exécuter le verrou. Le quatrième constructeur fonctionne séparément, pas encore dans la boucle. Les deux fragments entre acquisition et libération ont été vérifiés isolément : chacun met à jour son propre compteur. Un modèle sériel d’acquisition et de libération passe sur les relais isolés, sans exécuter le verrou Nintendo ni brancher le modèle à la boucle. Le premier chemin du troisième constructeur conserve un même état dans le banc et rejette une libération omise. Les raccords entre fragments restent explicites. Le chemin froid atteint maintenant l’interface du tas Wii U ; un modèle borné réserve 204 octets réels dans le banc et le jeu prend le chemin de succès. Le cas d’épuisement prend le chemin d’échec. Aucun démarrage complet ni résultat sous Windows n’est validé. Voir [le journal](JOURNAL-IA.md), [les preuves](PROGRESS.md) et [la feuille de route](ROADMAP.md).

## Répartition

| Responsable | Tâche | État |
| --- | --- | --- |
| Dot | Suivre la routine qui initialise le bloc alloué. Réservation, alignement, usage initial de l’adresse et chemin d’épuisement sont vérifiés dans le banc. | En cours |
| Astra | Faire une contre-expertise **documentaire** sur `__ghsLock` / `__ghsUnlock`. Confirmer la signature et la propriété du verrou avec une source indépendante de decaf, si possible. Dire si le 2 observé dans r3 peut être ignoré, ou si les sources ne permettent pas de trancher. Ne pas tracer le constructeur ni implémenter le runtime. | Source indépendante signalée dans le chat et vérifiée : [manuel Green Hills v2021.1](https://community.renesas.com/cfs-file/__key/communityserver-discussions-components-files/259/0576.build_5F00_v800.pdf#page=986), sur V850/RH850. La preuve Wii U reste ouverte. |
| Dot | Le modèle sériel est vérifié sur des relais isolés. Continuer après le nouveau garde et faire rendre la main au troisième avant d’intégrer le quatrième à la vraie boucle. | Ensuite |

**Blocage actuel :** le modèle sériel est vérifié sur fragments raccordés, sans parité Wii U établie ni retour complet. [Le code source de decaf](https://github.com/decaf-emu/decaf-emu/blob/master/src/libdecaf/src/cafe/libraries/coreinit/coreinit_ghs.cpp) utilise un verrou global sans paramètre ; observer r3 = 2 à cet endroit ne prouve pas qu’il s’agit d’un argument. L’absence de preuve ne doit pas être compensée par un faux succès.

## Règles de travail

- Astra peut créer `astra` depuis `main` si la branche n’existe pas, puis y déposer une note courte avec sources, conclusions, incertitudes et critères de test. Pour demander l’intégration : ouvrir une PR `astra` → `main` ou transmettre le lien à Bryanfury. Dot n’écrit pas sur `astra` et ne reprend pas une tâche qui lui est attribuée.
- Dot examine les différences, la provenance des sources et les tests avant toute intégration sur `main`. Pour une nouvelle fonctionnalité : test ciblé en échec avant l’implémentation, puis suite complète et vérification sur le banc concerné. N’écraser aucune branche et ne lancer aucune manipulation sur le PC de Bryanfury.
- Dépôt public : uniquement nos sources, nos tests synthétiques et la documentation. Ne publier ni WUA, ni RPX, ni données extraites, ni C généré depuis le jeu, ni manifestes privés, ni binaire du jeu. Aucun runtime d’émulation ni portage précompilé.
- Mettre à jour ce fichier à chaque avancée importante ; garder les entrées de session dans [JOURNAL-IA.md](JOURNAL-IA.md). Prévenir Bryanfury lorsqu’une relecture indépendante peut débloquer un point précis, sans ouvrir de tâche en parallèle par défaut.
