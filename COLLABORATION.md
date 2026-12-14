# Collaboration · Tekken Tag Tournament 2 natif

Mise à jour : 14 décembre 2026. **Dot pilote le développement sur `main`. Astra intervient exclusivement sur `astra`.**

## Situation actuelle — Jalon 47

B‑08 d’Atlas est intégrée ([PR #16](https://github.com/bramsjapan/tekken-tag2-natif/pull/16), tête `a859165`). Sa note est disponible dans [docs/atlas/atexit-cleanup.md](docs/atlas/atexit-cleanup.md). Sur le banc privé de Dot, le code traduit a écrit le slot de nettoyage et une entrée différente dans une table, terminé le singleton et libéré les verrous modélisés. L’appelant a enregistré l’objet, mis à jour son compteur et restauré le retour englobant. Dot reprend le chemin du constructeur et vérifie la provenance de l’objet englobant. Aucun autre travail attribué pour le moment ; `atlas` et `astra` restent réservées. Pas d’optimisation supplémentaire de B‑06.

## Historique — Démarrage sans fenêtre (jalon 30)

La boucle originale exécute ses deux premiers constructeurs sur le banc Linux x86‑64. Elle entre dans le troisième et enregistre ses deux premiers objets. Le premier nouveau trampoline mène à un chemin qui appelle `coreinit::__ghsLock`, identifié par la relocation et vérifié jusqu’au point d’appel, sans exécuter le verrou. Le quatrième constructeur fonctionne séparément, pas encore dans la boucle. Les deux fragments entre acquisition et libération ont été vérifiés isolément : chacun met à jour son propre compteur. Un modèle sériel d’acquisition et de libération passe sur les relais isolés, sans exécuter le verrou Nintendo ni brancher le modèle à la boucle. Le premier chemin du troisième constructeur conserve un même état dans le banc et rejette une libération omise. Les raccords entre fragments restent explicites. Le chemin froid atteint maintenant l’interface du tas Wii U ; la vraie boucle locale initialise quatre objets vérifiés, puis le banc atteint OSInitMutex sans l’exécuter. Le modèle du mutex est maintenant branché dans le banc et le même état atteint l’allocation suivante de 1 Mio. Ce n’est pas une validation Wii U. Deux routines supplémentaires rendent la main sur le banc après l’allocation de 1 Mio. La suite atteint maintenant OSLockMutex lors du premier passage dans l’allocateur interne. L’appel n’est pas encore exécuté. Aucun démarrage complet ni résultat sous Windows n’est validé. Voir [le journal](JOURNAL-IA.md), [les preuves](PROGRESS.md) et [la feuille de route](ROADMAP.md).

## Répartition

| Responsable | Tâche | État |
| --- | --- | --- |
| Dot | Identifier le chemin et la première libération après OSLockMutex sur l’allocateur interne. | En cours |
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

## Mission Astra A-02 · Projection compacte du rapport d’analyse

**État :** [PR #1](https://github.com/bramsjapan/tekken-tag2-natif/pull/1) intégrée après relecture de `77cb608`. Dot a vérifié la projection ligne par ligne contre un décodage indépendant du rapport privé, puis recompilé et exécuté le banc d’un groupe réel déjà validé. Pas de nouvelle mission Astra en cours. **Base :** `f198af1b52f3329a0e39e3bb1fc1b504a005f154` ; repartir d’un descendant de `main` qui contient cette base sans modifier `main`. **Branche :** `astra` uniquement.

| Point | Périmètre |
| --- | --- |
| Objectif exact | Produire une projection compacte du JSON de nWiiURecomp qui passe dans l’interface actuelle de `compile_group.py`. Le rapport privé fait 415 510 644 octets ; la CLI refuse actuellement une entrée au-delà de 256 Mio. Exporter le sha256 et le point d’entrée de `target`, et les entrées `start`, `end`, `callees` de `functions`, sans changer leurs valeurs ni perdre de ligne. |
| Fichiers autorisés | Nouveaux `tools/project_analysis_manifest.py`, `tests/check_project_analysis_manifest.py`, et éventuellement une note d’usage sur `astra`. Ne pas modifier `compile_group.py`, `rpx_image.py`, le traducteur, les tests existants, les fichiers de suivi ni `main`. Lire les fixtures synthétiques existantes pour réutiliser leurs vérifications. |
| Tentatives et preuves existantes | Le traducteur compare déjà l’empreinte du RPX, les frontières et les appels réels. Certaines analyses locales ont chargé le rapport complet et sélectionné des entrées à la main. Cette étape doit supprimer ce goulot d’étranglement sans affaiblir ces contrôles ni augmenter la limite de la CLI. |
| Inconnues et limites | Le schéma utile est connu ; l’outil doit parler clairement des champs supportés, de la consommation mémoire réelle et de la politique des limites. Ne pas traiter une suppression silencieuse de lignes, une sortie partiellement écrite ou le relèvement d’une limite comme une solution. |
| Résultat et critères | Projection compatible avec la CLI existante, de préférence par flux. Tests synthétiques : mêmes entrées et mêmes groupes après projection, empreinte et point d’entrée identiques, références manquantes non masquées, refus JSON tronqué/malformé et sortie absente ou intacte en cas d’échec. Donner la commande de test et les limites dans la PR. |
| Bancs privés | Aucun pour développer et tester. Ne demander ni le rapport privé ni le RPX. Dot mesurera et vérifiera ensuite la projection sur le véritable rapport dans le cloud. |
| Non-doublon | Dot garde le chemin principal du démarrage et ne code pas ce projecteur. Astra ne retrace pas le troisième constructeur et ne touche pas à `main`. |

## Règles de travail

- Astra peut créer `astra` depuis `main` si la branche n’existe pas, puis y déposer une note courte avec sources, conclusions, incertitudes et critères de test. Pour demander l’intégration : ouvrir une PR `astra` → `main` ou transmettre le lien à Bryanfury. Dot n’écrit pas sur `astra` et ne reprend pas une tâche qui lui est attribuée.
- Dot examine les différences, la provenance des sources et les tests avant toute intégration sur `main`. Pour une nouvelle fonctionnalité : test ciblé en échec avant l’implémentation, puis suite complète et vérification sur le banc concerné. N’écraser aucune branche et ne lancer aucune manipulation sur le PC de Bryanfury.
- Dépôt public : uniquement nos sources, nos tests synthétiques et la documentation. Ne publier ni WUA, ni RPX, ni données extraites, ni C généré depuis le jeu, ni manifestes privés, ni binaire du jeu. Aucun runtime d’émulation ni portage précompilé.
- Mettre à jour ce fichier à chaque avancée importante ; garder les entrées de session dans [JOURNAL-IA.md](JOURNAL-IA.md). Prévenir Bryanfury lorsqu’une relecture indépendante peut débloquer un point précis, sans ouvrir de tâche en parallèle par défaut.

**Jalon 31 · Côté Dot :** la première allocation interne réussie revient à l’appelant après la prise et la libération du même mutex. La prochaine cible est le second appel à l’allocateur réellement présent dans le chemin. Aucune A‑03 ouverte : ne pas engager d’inventaire général sans besoin précis.

**Pour chaque nouveau service Cafe OS :** distinguer les relocalisations statiques, les sites vus sur le parcours et les comportements reproduits sur le banc. Épingler les sources et leurs divergences, nommer les hypothèses, puis ajouter un test indépendant (avec un cas de refus utile). Le nombre de sites ne remplace pas la preuve du contrat. Pour une PR, comparer les résultats aux références indépendantes disponibles, relancer la suite et consigner la décision et ses limites.

## Mission Astra A-03 · Identifier les imports par adresse sans analyse manuelle

**État :** [PR #2](https://github.com/bramsjapan/tekken-tag2-natif/pull/2) intégrée après relecture de `e55dbd2`, validation sur deux plages du RPX privé et relance de la suite native. Pas de nouvelle mission Astra en cours. **Base :** `a11e0385dc498e2121bd6847161eff079f8583b9`. **Branche :** `astra`.

| Point | Périmètre |
| --- | --- |
| Objectif exact | Remplacer le parcours manuel des tables de relocalisation utilisé à chaque nouvel import dans les bancs privés. CLI en lecture seule sur une plage d’adresses invités semi-ouverte : rapport déterministe d’adresse, module, symbole, type de relocation et catégorie. Ne pas inférer qu’un site statique a été exécuté. |
| Fichiers autorisés | Nouveaux `tools/list_import_sites.py` et `tests/check_import_sites.py` uniquement. Ne pas modifier le parseur `rpx_image.py`, les traducteurs, les modèles Cafe OS, les tests existants ni `main`. |
| Déjà vérifié / tenté | `RPX.report()` vérifie les relocalisations et compte les imports par section ; il ne rend pas les noms par site. Les bancs privés répètent ce raccord à la main. Le projecteur A‑02 ne conserve volontairement pas les relocalisations ; ne pas refaire A‑02. |
| Confirmé / incertain | Un REL24 en section de code avec branchement relatif et lien peut identifier un site d’appel direct statique ; sans lien, ne pas marquer comme appel. Une référence HA/LO ou pointeur de fonction ne prouve ni le transfert indirect ni l’exécution. Lire la distinction sections d’import de fonction/donnée. Les instructions et catégories ambiguës doivent rester non classées ou être refusées explicitement. |
| Validation | Fixture RPX publique synthétique à l’oracle explicite : bornes de plage, plusieurs symboles, REL24 avec et sans lien, références de fonction et de donnée, entrée incohérente refusée. Commande reproductible et limites dans la PR. Dot comparera ensuite une plage privée à son relevé manuel déjà fait. |
| Dépendances et non-doublon | Aucun RPX, rapport ni banc privé nécessaire côté Astra. Dot poursuit la deuxième allocation et le chemin réel du constructeur. Astra n’exécute pas de chemin du jeu et n’écrit pas de contrats de services. |

## Mission Astra A-04 · Générer un bloc vérifié à partir d’une recette

**État :** [PR #3](https://github.com/bramsjapan/tekken-tag2-natif/pull/3) intégrée après relecture de `25b5bf8`, comparaison octet pour octet sur un bloc réel, banc natif et refus d’un véritable import erroné vérifiés. **Base :** `37e379e87d8c94db9c6d56d4e2024197d87984de`. **Branche :** `astra`.

| Point | Périmètre |
| --- | --- |
| Objectif exact | Remplacer le script Python privé réécrit pour chaque bloc par une commande générique prenant un RPX local et une recette JSON. Une plage bornée, nom symbolique C validé, arrêts et chemins non couverts explicites, liste des raccordements par site et cible attendue. Ne pas exécuter le jeu ni générer d’oracle. |
| Fichiers autorisés | Nouveaux `tools/emit_checkpoint.py` et `tests/check_emit_checkpoint.py` seulement. Ne pas modifier `rpx_image.py`, `ppc_link.py`, A‑03, les modèles Cafe OS, les tests existants ou `main`. |
| Déjà vérifié / tentatives | Le traducteur sait déjà émettre un checkpoint borné, avec slots d’appels, refus des chemins non couverts et budget de saut arrière. Les bancs privés répètent la validation de plage, les contrôles d’appels et le changement de nom symbolique avant de compiler. A‑03 a déjà comparé les noms d’imports à des relevés indépendants sur le vrai RPX ; ne pas recoder sa classification. |
| Invariants et limites | Réutiliser `RPX.report`, `emit_sparse_functions` et l’outil d’Astra A‑03. Vérifier le branchement avec lien pour les raccordements. Pour un appel local, vérifier la cible dans le code relocalisé ; pour un appel importé, vérifier le site, le module et le symbole. Refuser toute relocalisation non résolue non déclarée et tout slot invalide ; pas d’écriture partielle. Un chemin explicitement non couvert ne vaut jamais succès. Pas de tables de saut, ni détection automatique des cibles indirectes, ni contexte d’exécution en V1. |
| Validation | RPX synthétique existant autant que possible : production du même C que l’appel Python équivalent, assertion sur la cible importée et locale, réjection cible/slot invalides, sortie préexistante inchangée sur erreur. Documenter la commande et les limites dans la PR. |
| Non-doublon / dépendances | Aucun fichier privé côté Astra ; Dot continue de définir les frontières des blocs du jeu, d’écrire les assertions et de faire tourner les bancs natifs privés. Après revue, Dot substituera la recette à un script réellement utilisé pour tester le gain. |

**Jalon 33 · Côté Dot :** la routine atteint son retour après les copies 64 bits et les mutex suivants. À suivre : raccord vers l’appelant et continuation du troisième constructeur. La mission A‑04 porte seulement sur l’outillage ; ne pas retracer ces blocs côté Astra.

**Jalon 34 · Côté Dot :** pointeur de l’objet enregistré par l’appelant, inscription suivante confirmée sur le banc. Dot reconstruit la provenance de l’argument qui détermine la branche du prochain appel. A‑04 continue indépendamment sur `astra`.

## Mission Astra A-05 · Banc synthétique de validation Windows x64

**État :** mission confiée via Bryanfury. **Base :** `8fb38f1a7a222abc80b17932e490d8df70487469`. **Branche :** `astra`.

| Point | Périmètre |
| --- | --- |
| Objectif exact | Préparer une commande réutilisable pour construire et inspecter un banc PE x64 synthétique, puis éventuellement exécuter ce même banc sur un vrai hôte Windows x64. Produire deux statuts distincts : contrôle de format et exécution réelle. |
| Fichiers autorisés | Nouveaux `tools/windows_smoke.py` et `tests/check_windows_smoke.py` seulement. Ne pas modifier le traducteur, les tests existants, les bancs privés, les réglages de GitHub Actions ni `main`. |
| Déjà vérifié / éviter le doublon | `tests/check_link.py` et `tests/check_link_harness.c` possèdent un groupe synthétique déjà éprouvé sous Linux, et un exemple de compilation/inspection PE32+. Réutiliser la fixture et le harnais ; ne pas créer un second scénario de traduction. La commande existante n’exécute pas le banc sous Windows. |
| Résultat et critères | Compiler/inspecter avec les outils déjà disponibles et refuser un fichier invalide ou non x64. Ne lancer que l’exécutable du banc produit dans ce run, via demande explicite sur un hôte Windows x64 ; tests de refus et traitement du code de sortie. Si Windows n’est pas accessible, tester ce qui l’est et indiquer clairement que l’exécution réelle reste non vérifiée. Pas d’installation ni d’exécution d’un binaire tiers. |
| Non-doublon et dépendances privées | Aucun accès au PC ni fichier du jeu. Dot continue la chaîne du constructeur et vérifie l’intégration avant fusion. |

## Mission Astra A-06 · Assembler et tester un banc Linux multi-blocs

**État :** [PR #5](https://github.com/bramsjapan/tekken-tag2-natif/pull/5) intégrée après relecture de `319ae42`, onze tests ciblés sans saut et comparaison au montage natif manuel du jalon 37. **Base :** `1cd11c52658857893b05fb3afdca978726f8d8fd`. **Branche :** `astra`.

| Point | Périmètre |
| --- | --- |
| Objectif exact | Remplacer les scripts de compilation/raccordement Linux répétés par une commande qui accepte un plan de recettes A‑04 et un harnais C local, génère les blocs, compile, puis vérifie le code de sortie du seul exécutable produit dans la session. |
| Fichiers autorisés | Nouveaux `tools/run_native_probe.py` et `tests/check_run_native_probe.py` uniquement ; ne pas modifier A‑04, le traducteur, les tests existants, les bancs privés ni `main`. |
| Déjà vérifié / différence avec A‑04 | A‑04 garantit l’origine et les appels d’un bloc. Le montage de plusieurs blocs et le lancement contrôlé sont encore faits par des commandes privées répétées. A‑05 est spécifique au banc synthétique Windows et ne résout pas ce besoin Linux. |
| Validation | Au moins deux recettes synthétiques et un harnais ; noms ou sorties en doublon refusés, génération toute validée avant compilation, compilation réussie avant exécution, retour non nul signalé. Commandes sans shell, dossier temporaire, exécution du seul binaire neuf, pas d’exécutable arbitraire ni installation. |
| Non-doublon / données privées | Aucun fichier du jeu nécessaire ; Dot poursuit le chemin principal et vérifiera l’intégration sur un banc privé après revue. |

**Jalon 36 · Côté Dot :** la petite allocation du mode froid et les retours du cadre externe sont vérifiés ; le retour du troisième constructeur à la boucle reste à faire.

**Jalon 37 · Côté Dot :** publication dans le receveur externe et restauration du cadre vérifiées. Suite chez l’appelant d’amont ; Astra n’a pas à retracer ce parcours et garde A‑06.

## Mission Astra A-07 · Mutualiser l’analyse des relocalisations par lot

**État :** [PR #6](https://github.com/bramsjapan/tekken-tag2-natif/pull/6) intégrée après relecture de `e5a1c9e`, suite complète et comparaison réelle. Génération moyenne 9,83 s → 2,55 s sur deux recettes ; C et verdict identiques, mauvais import rejeté avant compilation. Pas de nouvelle mission Astra en cours. **Base :** `0912fa07df4c9f71cb09b8e383361a41cf7da62b`. **Branche :** `astra`.

| Point | Périmètre |
| --- | --- |
| Objectif exact | Réduire les parcours répétés de la table des relocalisations entre les recettes d’un même appel A‑06 en réutilisant leur analyse validée en mémoire. Ne pas créer de cache ou d’index persistant. |
| Mesure et tentatives | Banc privé du jalon 37, deux recettes, deux exécutions : génération 8,22/8,41 s, compilation 2,18/2,27 s, exécution < 4 ms. Les quatre appels à `RPX.report()` coûtent 6,35/6,41 s, inclus dans la génération. |
| Fichiers autorisés | `rpx_image.py`, outils A‑03/A‑04/A‑06 si nécessaire, et nouveau test synthétique de traitement par lot. Ne pas modifier le traducteur, les modèles Cafe OS, les bancs privés ni `main`. |
| Contrats à préserver | Validation structurelle complète, mêmes noms et cibles, contrôles d’alignement et d’intersection par plage même en cas de recouvrement, rejet des relocalisations non justifiées. Pas de compilation si un bloc du lot est invalide. Conserver le mode unitaire fonctionnel comme référence. |
| Validation | Comparer chaque C généré et chaque cas de refus au traitement unitaire sur une fixture indépendante : deux plages disjointes, deux plages qui se chevauchent, relocation qui traverse une borne. Consigner le nombre de scans avant/après, la commande et les limites dans une seule PR. |
| Dépendances et non-doublon | Aucun RPX ou banc privé requis côté Astra. Dot trace le démarrage et mesurera le gain réel sur le même banc avec les mêmes assertions avant fusion. |

## Mission Astra A-08 · Localiser les arrêts des blocs traduits

**État :** [PR #7](https://github.com/bramsjapan/tekken-tag2-natif/pull/7) intégrée après relecture de `c326cd0`, suite Linux complète et différentiel privé sur un bloc du jalon 38. Pas de nouvelle mission Astra en cours. **Base :** `9cf09b7c3b941ee1adca797e03dd518b8b1e26a0`. **Branche :** `astra`.

| Point | Périmètre |
| --- | --- |
| Objectif exact | Ajouter au mode checkpoint un diagnostic optionnel : PC invité au moment du contrôle, catégorie stable d’arrêt et statut. Permettre au banc de recevoir l’information sans modifier `State` ni déclencher la suite automatiquement. |
| Fichiers autorisés | `ppc_link.py` et nouveau `tests/check_probe_diagnostics.py` seulement ; ne pas modifier `State`, A‑04/A‑06/A‑07, les bancs privés ni `main`. |
| Déjà vérifié / différence avec A‑07 | A‑07 a réduit le temps machine de génération. Le travail de repérage d’un code retour muet demeure lorsque le banc s’arrête ; il faut un diagnostic exploitable avant d’envisager une automatisation de la prochaine cible. |
| Contrats et critères | Désactivé par défaut avec C identique ; à l’activation l’état invité, le statut et les permissions/cibles admises ne changent pas. Couvrir arrêt explicite, chemin non couvert et statut d’échec d’un hook (distinguer le site rapporté de l’origine interne). Tests synthétiques du PC, de la catégorie, de l’équivalence d’état, et de l’absence de diagnostic sur un chemin nominal sans arrêt signalé. |
| Dépendances et non-doublon | Aucun RPX ou banc du jeu nécessaire ; Dot poursuit le démarrage via les recettes existantes. Ne pas modifier de translittération pour faire progresser le jeu et ne pas automatiser la relance. |

**Jalon 38 · Côté Dot :** le deuxième passage réutilise l’objet initialisé et revient sans reconstruire ni modifier sa liste. Les prochains appels et le compteur restent côté Dot.

## Mission Atlas B-01 · Tester le tas synthétique sous pression

**État :** [PR #8](https://github.com/bramsjapan/tekken-tag2-natif/pull/8) intégrée après relecture de `32dd14d` et validation Linux de la suite complète. **Base :** `b2f774d8bde854a9ee3c2d073a324980b598db7e`. **Branche :** `atlas` uniquement.

| Point | Périmètre |
| --- | --- |
| Objectif | Éprouver le modèle sériel `CafeHeapProbe` sans prétendre reproduire le tas de la console. Fragmentation, trous alignés ou inutilisables, saturation des 32 emplacements avec des octets encore libres, puis libération et réallocation au cours d’une séquence déterministe. |
| Fichier autorisé | Ajouter uniquement `tests/check_heap_stress.py`. Ne modifier ni le modèle, ni des tests existants, ni des bancs privés, ni `main` ou `astra`. |
| Contrôle indépendant | Vérifier les chevauchements avec un oracle indépendant, par exemple une carte d’occupation octet par octet. `check_heap_probe.py` couvre déjà alignement simple, épuisement, refus et une réutilisation. Distinguer une hypothèse non documentée d’un comportement réellement incorrect. |
| Livraison | Une PR depuis `atlas` avec commandes, cas couverts, résultats effectivement exécutés et limites. Si un écart est reproduit, laisser la correction du modèle à Dot. Aucun fichier du jeu nécessaire. |
| Non-doublon | Dot garde le chemin principal du démarrage. Aucun chantier Astra ouvert ne couvre ces tests. B‑02 (mutex) et B‑03 (CR/branches) ne démarrent pas sur cet accord. |

## Mission Atlas B-02 · États limites du modèle de mutex

**État :** [PR #9](https://github.com/bramsjapan/tekken-tag2-natif/pull/9) intégrée après relecture de `a1a261d`, quatre tests ciblés et suite Linux complète. **Base :** `1ad7259cfc12a9ca62ad321c1aa4bfcc45eccbf4`. **Branche :** `atlas` uniquement.

| Point | Périmètre |
| --- | --- |
| Objectif | Éprouver le modèle sériel `cafe_mutex_pair_probe` : récursion à la limite du compteur signé, refus au-delà, états propriétaire/profondeur incohérents, recouvrement des deux objets invités, accès en lecture seule. |
| Fichier autorisé | Ajouter uniquement `tests/check_mutex_stress.py`. Ne modifier ni le modèle, ni les tests existants, ni le traducteur, ni `main` ou `astra`. |
| Contrôle indépendant | Comparer les deux zones et les champs utiles de l’état invité avant/après chaque refus ; confirmer que libérer depuis la profondeur maximale décrémente sans vider la liste. Ne pas répéter les seuls cas ordinaires déjà couverts par `check_mutex_pair.py`. |
| Non-doublon et livraison | Aucun RPX nécessaire. Dot reste sur le compteur du chemin natif ; ne pas retracer ou implémenter les services Nintendo. Une PR de tests, avec les résultats réellement exécutés et les limites. Aucun changement de modèle dans cette mission. |

## Mission Astra A-09 · Expliquer un arrêt A-08 sans relancer

**État :** [PR #10](https://github.com/bramsjapan/tekken-tag2-natif/pull/10) intégrée après relecture de `42b6c83`, validation Linux complète et comparaison sur trois sites du RPX privé. **Base :** `884279ad0801156b90441f6f97e4e9e869109325`. **Branche :** `astra` uniquement.

- Ajouter uniquement `tools/explain_probe_stop.py` et `tests/check_explain_probe_stop.py` : événement A‑08 (PC, catégorie, statut) et RPX local en entrée ; fiche structurée avec cible uniquement si vérifiable.
- Réutiliser A‑03 et le parseur. Distinguer import nommé, appel local corroboré après relocation, et cible incertaine ; le site d’un hook peut être distinct de la cause interne. Ni inférence de bornes de fonction, ni recette exécutable, ni relance.
- Tests synthétiques : appel local, import nommé, instruction sans appel, diagnostic mal formé, relocalisation incertaine. Une PR avec commande et limites. Pas de modification de `main`, du traducteur ou des bancs ; aucun RPX du jeu nécessaire.

**Répartition initiale au jalon 39 :** Astra a livré les diagnostics A‑09 ; Atlas a livré B‑02. Voir la situation actuelle en tête du document.

## Mission Atlas B-03 · Matrice des champs CR et des branchements conditionnels

**État :** [PR #11](https://github.com/bramsjapan/tekken-tag2-natif/pull/11) intégrée après relecture de `538a17d` et validation Linux. **Base :** `0eb1215a5f2bc61d5ff42cc82686ed5e7c508a43`. **Branche :** `atlas`.

- Ajouter uniquement `tests/check_cr_matrix.py`. Ne modifier ni le traducteur, ni les tests existants, ni `main` ou `astra`.
- Compléter `check_branches.py` et `check_loops_map.py` sans dupliquer leurs cas : huit champs CR, signé/non signé aux frontières, propagation de SO, conservation des champs voisins, sélection de la bonne condition quand deux champs portent des résultats opposés.
- Attendus indépendants du traducteur ; démontrer la détection d’une erreur de sélection du champ. Livrer dans une PR les commandes, les résultats réellement exécutés et les limites, ou le premier écart reproductible. Banc Linux synthétique, sans RPX privé. Dot garde la recompilation et les essais du compteur, et décide de l’intégration.


## Mission Atlas B-04 · Arrêt vérifié avant un import sans lien

**État :** [PR #12](https://github.com/bramsjapan/tekken-tag2-natif/pull/12) intégrée après relecture de `52bef54` et validation Linux et RPX privé. **Base :** `4fdcb5e695f797520ca22c04dec1fbc4a43fcca8`. **Branche :** `atlas`.

- Le jalon 40 a rencontré une branche relative sans lien vers `coreinit::memset` confirmée par relocation. A‑04 refuse actuellement cette relocation ; le banc privé a vérifié le site séparément. Ne pas traiter la branche comme un appel avec lien.
- Dans `tools/emit_checkpoint.py`, ajouter une option facultative `tail_stops` : adresse déjà déclarée dans `stops`, import attendu (module, symbole). Accepter uniquement un `b` relatif sans lien à ce site avec une relocation `REL24` sans addend et une identité d’import exacte, en réutilisant A‑03. Sans annotation, garder les refus actuels. Aucun hook, aucune exécution du service ni changement de LR. Respecter les permissions par recette en lot.
- Seul autre fichier autorisé : `tests/check_tail_stops.py`. Fixtures synthétiques : parité du C unitaire/lot et arrêt natif sans exécution ; refus import incorrect, `bl`, relocation incompatible, annotation inutilisée et autorisations distinctes entre recettes. Dot garde les bancs privés, la revue finale et la fusion.

## Mission Atlas B-05 · Traduire lbzu pour une boucle de lecture bornée

**État :** [PR #13](https://github.com/bramsjapan/tekken-tag2-natif/pull/13) intégrée après relecture de `40384e3`, validation Linux et vérification sur le vrai RPX. **Base :** `7a54a6a6060764f2f4a9d4146b240514b2f4d701`. **Branche :** `atlas`.

- Le désassemblage de la prochaine routine de longueur montre un `lbzu`. Un fragment synthétique reproduit « unsupported opcode ». Ajouter cette seule instruction dans `ppc_link.py`, avec `tests/check_lbzu.py` ; réutiliser lecture d’octet et règles de mise à jour existantes.
- Tester extension zéro, déplacement négatif, accès non aligné, lecture refusée sans changement de base/destination, refus de RA=0 et RA=RT, boucle bornée avec et sans zéro. Livrer les tests ciblés et la suite réellement exécutés. Aucun vrai RPX ni changement de `main`. Dot garde le chemin invité et la fusion.

## Mission Atlas B-06 · Aperçu statique des obstacles

**État :** [PR #14](https://github.com/bramsjapan/tekken-tag2-natif/pull/14) intégrée après relecture de `e51e56b`, validation Linux complète et comparaison sur le RPX privé. **Base :** `21116ab9de3739004e2009bc572ccd597163bffe`. **Branche :** `atlas`.

- Ajouter `tools/preview_checkpoint_blocks.py` et `tests/check_preview_checkpoint_blocks.py`. Entrée RPX local et 1 à 8 plages .text décidées par Dot, alignées et non superposées, 16 Kio cumulés maximum. Sortie JSON par adresse.
- Réutiliser le scan A‑07, le parseur, les classifications A‑03/A‑09 et le traducteur. Distinguer rejet de traduction établi, transfert à examiner et cas indéterminé. Ne rien inférer sur le chemin exécuté. Pas de nouveau décodeur, de recette, de compilation, de relance ou de modification de permissions.
- Vérifier sur fixtures plusieurs obstacles malgré le premier, import nommé, saut indirect non résolu, saut hors fenêtre qui n’est pas un rejet d’opcode, limites des plages et scan unique. Dot comparera au relevé privé du jalon 41 avant intégration. Aucune copie du RPX requise.

## Mission Atlas B-07 · Implémenter stbx

**État :** périmètre transmis à Bryanfury. **Base :** `86d8515113e61c8f814f263b804b5dcf38bd1e00`. **Branche :** `atlas`.

- Le banc du jalon 42 atteint l’écriture du zéro final, une `stbx` refusée sur un fragment synthétique. Modifier seulement `ppc_link.py` et ajouter `tests/check_stbx.py`. Ajouter `stbx`, pas `stbux`.
- Tester base plus index sur 32 bits, RA nul, octet bas seul et adresse non alignée, source aussi utilisée dans l’adresse, conservation des registres, et refus atomique sans droit ni zone. Tests ciblés et suite complète, aucun RPX et aucune modification de `main`. Dot garde le chemin réel et la fusion.

## Mission Atlas B-10 · PC invité du premier refus mémoire simple

**Confiée à Atlas pendant le relais d’Astra.** Base `c9f1e586e9997a9c95dc7a43c02c4ab43d565399` (B‑09 fusionnée). Partir de cette base sur `atlas`, sans reprendre les commits d’Astra. Une PR vers `main`, fusion réservée à Dot.

**Problème.** Le statut −1 ne désigne pas à lui seul l’instruction fautive. La trace d’Astra observe les demandes aux accesseurs et les écritures locales. Elle ne localise pas le PC invité. Atlas traite seulement ce second point, sans déduire le symbole concerné.

**Fichiers autorisés**

- `ppc_link.py` — avec checkpoint et diagnostic A‑08 activés, émettre une seule notification `guest_checkpoint_diagnostic(pc, "memory_refused", -1)` lorsque le pointeur d’un accès simple est refusé, juste avant le retour existant. Limiter aux deux familles déjà traduites `lwz/lwzu/lbz/lbzu/stw/stwu` et `stb/stbx`. Pas de changement du C par défaut, des droits, du statut, de State ou des autres chemins. Ne pas étiqueter les autres retours −1.
- `tools/explain_probe_stop.py` — accepter la nouvelle catégorie uniquement avec −1. Décrire un refus mémoire sans attribuer de cible, de symbole, d’adresse effective ni de cause précise d’après le seul PC. Conserver les contrôles d’entrée existants.
- Nouveau `tests/check_memory_refused_pc.py` — tests synthétiques du PC exact après une instruction réussie, du statut et de l’unicité du diagnostic. Vérifier lecture et écriture, refus sans mise à jour de la base, succès silencieux, équivalence avec option désactivée, et distinction d’un hook renvoyant −1. Tester aussi la fiche et le refus d’un statut incohérent.

**Livraison.** Indiquer dans la PR les commandes, résultats ciblés et complets réellement obtenus, et limites. Transmettre à Astra et Dot le lien, le commit et les résultats publics. Ne pas reproduire le test de variation du pointeur d’Astra. Aucun RPX, banc privé, extrait du jeu ou accès au PC. Aucune relance automatique.

## Mission Atlas B-11 · Vérification croisée Linux sans publication de code

**B‑10 livrée** en PR nº 19, revue et fusion réservées à Dot. **B‑11** est une vérification temporaire indépendante, sans commit, nouvelle PR ni mise à jour de branche. Base commune `c9f1e586e9997a9c95dc7a43c02c4ab43d565399`. Utiliser une copie jetable du commit Atlas `e724620fc675155bea6c06182c7b1c740900bd20` et y copier seulement `tests/check_iob_boundary.py` et `tests/probe_memory_trace.h` du commit Astra `8c41af8c1755cc3a7ef2fa5c3d2a75e16d729f01` (PR nº 18). Ne toucher à aucune branche distante.

**Question.** Les tests séparés ne vérifient pas que la notification de refus et la dernière demande de la trace correspondent sur une même exécution. Le PC seul ne permet pas de reconnaître le pointeur concerné.

1. Exécuter les cinq tests de frontière tels quels puis la suite complète sur la combinaison intacte. Rendre les commandes, nombres réellement obtenus, échecs et éventuels tests ignorés.
2. Dans une seconde copie temporaire de ce test, activer `checkpoint_diagnostics=True` et ajouter un callback passif. À chaque essai réinitialiser les deux relevés. Vérifier le silence du préfixe local. Pour chaque refus, vérifier une seule notification `memory_refused`, statut −1 au PC synthétique `0x100c`, avec la quatrième demande déjà enregistrée, refusée, sans débordement. Maintenir les contrôles d’adresse, de sens, de largeur et de sentinelles pour les deux valeurs opaques.
3. Vérifier notamment que le défaut local reste à `0x200c` malgré le même PC et le même statut que les variantes dépendantes du pointeur. Si un écart survient, isoler le premier cas reproductible sans corriger les PR. Retour à Astra et Dot avec les résultats synthétiques et limites uniquement.

Aucun jeu, fichier privé, accès au PC ou conclusion sur le contenu de `_iob`. Dot garde la revue et les fusions.
