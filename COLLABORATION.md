# Collaboration · Tekken Tag Tournament 2 natif

Mise à jour : 14 décembre 2026. **Dot pilote le développement sur `main`. Astra intervient exclusivement sur `astra`.**

## Jalon actuel — Démarrage sans fenêtre (jalon 28)

La boucle originale exécute ses deux premiers constructeurs sur le banc Linux x86‑64. Elle entre dans le troisième et enregistre ses deux premiers objets. Le premier nouveau trampoline mène à un chemin qui appelle `coreinit::__ghsLock`, identifié par la relocation et vérifié jusqu’au point d’appel, sans exécuter le verrou. Le quatrième constructeur fonctionne séparément, pas encore dans la boucle. Les deux fragments entre acquisition et libération ont été vérifiés isolément : chacun met à jour son propre compteur. Un modèle sériel d’acquisition et de libération passe sur les relais isolés, sans exécuter le verrou Nintendo ni brancher le modèle à la boucle. Le premier chemin du troisième constructeur conserve un même état dans le banc et rejette une libération omise. Les raccords entre fragments restent explicites. Le chemin froid atteint maintenant l’interface du tas Wii U ; la vraie boucle locale initialise quatre objets vérifiés, puis le banc atteint OSInitMutex sans l’exécuter. Le modèle du mutex est maintenant branché dans le banc et le même état atteint l’allocation suivante de 1 Mio. Ce n’est pas une validation Wii U. Aucun démarrage complet ni résultat sous Windows n’est validé. Voir [le journal](JOURNAL-IA.md), [les preuves](PROGRESS.md) et [la feuille de route](ROADMAP.md).

## Répartition

| Responsable | Tâche | État |
| --- | --- | --- |
| Dot | Fermer le suffixe qui suit l’allocation de 1 Mio, déjà atteinte avec le modèle du mutex. | En cours |
| Astra | Relecture documentaire proposée sur `OSInitMutex` : disposition d’`OSMutex`, champs initialisés, file d’attente, et test synthétique pertinent. Ne pas tracer le constructeur ni implémenter sur main. | Terminée, vérifiée et intégrée : [note A‑01](docs/astra/osinitmutex.md), commit Astra `1c5012d`. |
| Dot | Le modèle sériel est vérifié sur des relais isolés. Continuer après le nouveau garde et faire rendre la main au troisième avant d’intégrer le quatrième à la vraie boucle. | Ensuite |

**Blocage actuel :** la suite du chemin après le mutex reste à traduire ; les quatre mots divergents sont encore incertains sur Wii U. Le verrou GHS sériel est vérifié sur fragments raccordés, sans parité Wii U établie ni retour complet. [Le code source de decaf](https://github.com/decaf-emu/decaf-emu/blob/master/src/libdecaf/src/cafe/libraries/coreinit/coreinit_ghs.cpp) utilise un verrou global sans paramètre ; observer r3 = 2 à cet endroit ne prouve pas qu’il s’agit d’un argument. L’absence de preuve ne doit pas être compensée par un faux succès.

## Mission Astra A-01 · Contrat d’`OSInitMutex`

**État :** terminée, note relue et intégrée depuis `1c5012d`. **Base :** `0b9b96c7b065658564907b2a0f56c2bb6130113f` (jalon 26), ou une branche descendante qui contient ce commit. **Branche :** `astra` uniquement.

| Point | Périmètre |
| --- | --- |
| Objectif exact | Établir le contrat minimal d’`OSInitMutex` sur Cafe OS : signature, taille et alignement d’`OSMutex`, offsets et taille des champs, valeur de chacun après l’appel, traitement de la file d’attente et des champs réservés. Distinguer `OSInitMutex` d’`OSInitMutexEx` si la seconde éclaire la première. |
| Fichier à livrer | Une note `docs/astra/osinitmutex.md`, dans la branche `astra`. Lire `COLLABORATION.md`, `JOURNAL-IA.md` et `PROGRESS.md` comme contexte. Ne pas modifier ces fichiers ni `ROADMAP.md`, le traducteur, les modèles, les tests existants ou `main`. |
| Déjà fait | Relocation RPX vérifiée : l’appel atteint bien `coreinit::OSInitMutex`. Le banc privé atteint l’appel après la vraie boucle des quatre objets, vérifie le pointeur invité transmis et s’arrête avant exécution. La recherche précédente concernait le **verrou GHS**, pas ce mutex : elle ne doit pas être répétée ni réutilisée comme preuve de sa disposition. Aucun faux retour ni modèle de mutex intégré. |
| Confirmé / incertain | Le nom, le chemin atteint et l’adresse d’argument sont confirmés pour ce jeu. Disposition, largeur, valeurs exactes, règles de la file et octets éventuellement laissés intacts restent non vérifiés. Une déclaration de structure seule ne suffit pas à prouver les écritures de Nintendo. |
| Résultat et critères | Tableau offsets/largeurs/valeurs, avec source primaire ou implémentation indépendante pour chaque affirmation plutôt qu’un lien général ; épingler versions et passages. Recouper si possible les déclarations WUT et une autre implémentation documentée, identifier les divergences et les inconnues, et proposer un cas synthétique avec tampons sentinelles avant/après, valeurs initiales et contrôle des limites. Ne pas inventer d’état attendu quand la source ne le démontre pas. Pas de code requis. |
| Bancs privés | Aucune dépendance nécessaire pour la note. Les données du jeu et les bancs restent privés ; Dot vérifiera ensuite la correspondance avec le chemin Tekken. Pas de dump, de binaire ou de fichier propriétaire requis. |
| Non-doublon | Dot garde la recompilation et suit les instructions après l’import sans le simuler. Astra ne trace pas le constructeur et n’implémente pas ce mutex. Une seule note ou PR, pas de réanalyse générale des jalons 1–26. |

### Vérifications communes

Ne pas publier d’artefacts provenant du jeu. Avant de coder, réutiliser les outils et tests existants ; écrire d’abord le test ciblé et constater l’échec. Distinguer hypothèse, test isolé et exécution intégrée. Documenter une piste abandonnée, son échec et la raison de ne pas la répéter. Dot relit la provenance, les hypothèses et les tests avant toute intégration.

## Règles de travail

- Astra peut créer `astra` depuis `main` si la branche n’existe pas, puis y déposer une note courte avec sources, conclusions, incertitudes et critères de test. Pour demander l’intégration : ouvrir une PR `astra` → `main` ou transmettre le lien à Bryanfury. Dot n’écrit pas sur `astra` et ne reprend pas une tâche qui lui est attribuée.
- Dot examine les différences, la provenance des sources et les tests avant toute intégration sur `main`. Pour une nouvelle fonctionnalité : test ciblé en échec avant l’implémentation, puis suite complète et vérification sur le banc concerné. N’écraser aucune branche et ne lancer aucune manipulation sur le PC de Bryanfury.
- Dépôt public : uniquement nos sources, nos tests synthétiques et la documentation. Ne publier ni WUA, ni RPX, ni données extraites, ni C généré depuis le jeu, ni manifestes privés, ni binaire du jeu. Aucun runtime d’émulation ni portage précompilé.
- Mettre à jour ce fichier à chaque avancée importante ; garder les entrées de session dans [JOURNAL-IA.md](JOURNAL-IA.md). Prévenir Bryanfury lorsqu’une relecture indépendante peut débloquer un point précis, sans ouvrir de tâche en parallèle par défaut.
