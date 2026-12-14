# Journal de sessions — Tekken Tag Tournament 2 natif

## 2026-12-14 — Jalons 45–47 : installation du nettoyage et retour au constructeur appelant

**Ce qui a été fait :**
- Fusion de B‑08 après contrôle des sources épinglées. Exécuté le stockage du pointeur de nettoyage, distingué de l’inscription du callback dans la table. Le singleton finit sa seconde chaîne, publie ses pointeurs et retourne. L’appelant range l’objet retourné, actualise le compteur de références et restaure le retour d’origine.

**Décisions techniques prises et pourquoi :**
- Adresse du slot distincte de sa valeur ; zéro injecté comme état de départ du banc, jamais le pointeur attendu. Les deux relocalisations d’import sont justifiées séparément et seules ces deux entrées sont liées à une adresse du banc privé. Aucune exécution de callback. Même propriétaire de verrou suivi avant et après chaque pont ; pas d’extension de l’outil général.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Linux, RPX privé : emplacement et mot gros-boutiste écrits, tables distinctes, sentinelles préservées, lecture seule et omission du stockage refusées. Témoins sans libération interne, sans deuxième copie, sans libération finale du singleton, et sans libération chez l’appelant, tous détectés.
- Compteur de l’objet : chemin normal 2 → 3 et témoin indépendant au maximum non signé sans débordement. Pile, registres sauvés et retour englobant vérifiés. Suite publique : 151 tests, PE inspecté sans exécution Windows.

**Limites connues / pas encore gérées :**
- Le montage est un banc Linux de fragments raccordés, sans chargeur Cafe général ni contrat Nintendo prouvé. Le pointeur de sortie n’est pas appelé. Pas de démarrage bout en bout.

**Prochaine étape prévue :**
- Reproduire la provenance du receveur de l’objet englobant dans le vrai bloc précédent, puis poursuivre ses premières écritures et retrouver le chemin de retour du constructeur.


## 2026-12-14 — Jalons 43–44 : retour de l’affectation et entrée dans l’enregistrement de nettoyage

**Ce qui a été fait :**
- Relu et fusionné B‑07 (PR #15, tête `d51ff8b`). Le banc privé franchit l’écriture du zéro final, restaure les deux cadres, poursuit chez l’appelant et atteint la seconde acquisition du verrou global dans le chemin d’enregistrement de nettoyage.

**Décisions techniques prises et pourquoi :**
- Les raccords d’épilogue sont bornés et leurs destinations vérifiées ; les registres et retours attendus sont contrôlés, sans retour fictif dans un chemin inconnu. Le modèle garde le même propriétaire et la même instance de verrou. Le pointeur de donnée importé n’est ni deviné ni remplacé par un succès.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- B‑07 : quatre tests synthétiques sur l’octet faible, l’addition et les aliases, les permissions et l’absence de changement des registres ; suite Linux 151/151. Vérification du format PE seulement.
- RPX privé : octets voisins et métadonnées de chaîne intacts, retours observés, omission du terminateur et omission de la copie détectées séparément. Ensuite : garde froid devenu 1, même propriétaire et profondeur 2, omission de la seconde acquisition détectée. Inventaire de la paire HA/LO pour `__atexit_cleanup` et refus reproduit sans résolution de donnée.

**Limites connues / pas encore gérées :**
- Le banc est un parcours borné et raccordé sous Linux sur état reconstitué. La donnée importée, la table de nettoyage et la sortie du verrou ne sont pas encore validées. Aucun démarrage complet ni résultat sous Windows.

**Prochaine étape prévue :**
- Vérifier le contrat du slot importé `coreinit::__atexit_cleanup`, puis tester un raccord d’adresse borné et synthétique avant de reprendre l’enregistrement côté RPX. Ne pas étendre B‑06.


## 2026-12-14 — Jalon 42 : premier caractère copié sous verrou

**Ce qui a été fait :**
- Reproduit le jalon 41 et raccordé l’affectation de la chaîne. Le vrai code confirme que la source est en dehors de l’objet et choisit le stockage court. Le banc reproduit la copie d’un octet au site importé identifié et le code traduit écrit la longueur.

**Décisions techniques prises et pourquoi :**
- Le pont `memcpy` est privé et borné au cas observé. L’autre site de copie, non atteint, n’a pas de comportement supposé. Arrêt explicite avant `stbx`, qui doit écrire le nouveau zéro de fin ; pas de retour simulé ni de publication.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Banc Linux du RPX privé : source distincte, octet d’origine jusque dans l’objet court, longueur à 1, capacité inchangée, autres octets sentinelles conservés, verrou GHS encore détenu et global non publié. Omission volontaire de la copie détectée lors de la comparaison mémoire ; le cas négatif précédent reste actif. Un fragment synthétique reproduit le refus actuel de `stbx`.

**Limites connues / pas encore gérées :**
- Pas d’implémentation générale de `memcpy`, pas d’écriture du terminateur ni de retour complet. Pas d’exécution Windows.

**Prochaine étape prévue :**
- Atlas traite `stbx` sur un test autonome (B‑07). Dot conserve le retour, puis la publication du compteur et la libération. Pas de nouvelle optimisation de B‑06.

## 2026-12-14 — B-06 : aperçu statique relu et mesuré

**Ce qui a été fait :**
- Relu et fusionné la [PR Atlas #14](https://github.com/bramsjapan/tekken-tag2-natif/pull/14), commit `e51e56b`. L’outil donne un aperçu statique sur 1 à 8 plages sélectionnées, sans produire de recette ni lancer de code.

**Décisions techniques prises et pourquoi :**
- Comparer à l’inventaire par plage (relocations, désassemblage LLVM et refus explicites du traducteur), pas au nombre de lignes. Conserver la séparation entre dépendance, rejet d’opcode et site indéterminé.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Dix tests ciblés, suite de 147 tests sous Linux sans saut, `verify-leaf.sh` et `verify.sh --windows` réussis. Sur RPX privé, le vrai `memset` sans lien est une dépendance ; `lbzu` est rejetée avec le traducteur d’avant B‑05 et ne l’est plus après.
- Trois plages incluant l’affectation qui suit le jalon 41 : mêmes 11 dépendances et même absence de rejet que l’inventaire indépendant. Deux mesures alternées : 11,50 et 10,76 s contre 2,40 et 2,37 s, moyenne 11,13 → 2,39 s (4,66× sur ce relevé).

**Limites connues / pas encore gérées :**
- Mesure de collecte locale, ni gain global ni preuve d’un chemin exécuté. Les fenêtres supplémentaires ne montrent pas d’opcode explicitement rejeté ; elles indiquent des appels et sauts à examiner. Aucun nouveau jalon de démarrage.

**Prochaine étape prévue :**
- Dot utilise l’aperçu pour préparer l’affectation du jalon 41. Pas de nouvelle mission opcode pour Atlas sans rejet corroboré sur une plage utile.

## 2026-12-14 — Cadrage B-06 : anticiper les obstacles statiques

**Ce qui a été fait :**
- Comparé l’aperçu proposé aux outils A‑03, A‑04, A‑07, A‑08 et A‑09 ; défini dans `COLLABORATION.md` un rapport pour les prochaines plages explicitement choisies.

**Décisions techniques prises et pourquoi :**
- Séparer rejet établi du traducteur, transfert à examiner et cas indéterminé. Ne rien inférer sur les chemins exécutés.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Aucun à ce stade ; les critères portent notamment sur la distinction entre rejet d’opcode et dépendance de contexte.

**Limites connues / pas encore gérées :**
- Outil encore à implémenter. Pas de preuve d’atteignabilité, de compilation ou de relance et aucun changement de permissions.

**Prochaine étape prévue :**
- Atlas réalise B‑06 sur sa branche. Dot vérifiera son utilité sur les prochaines fenêtres privées du jalon 41.

## 2026-12-14 — B-05 et jalon 41 : lecture de chaîne intégrée sous verrou

**Ce qui a été fait :**
- Relu et fusionné la [PR Atlas #13](https://github.com/bramsjapan/tekken-tag2-natif/pull/13), tête `40384e3`. La traduction x86-64 prend en charge `lbzu`.
- Enchaîné sur le banc privé du jalon 40 : initialisation de l’objet chaîne court, contrôle du rétablissement de la pile, puis exécution de la vraie routine de longueur sur les données du RPX. Le banc s’arrête juste avant l’appel d’affectation, avec la longueur dans le registre d’argument prévu.

**Décisions techniques prises et pourquoi :**
- Respecter les accès invités bornés et n’actualiser la base qu’après une lecture réussie. La branche alternative qui appelle `memcpy` ne rend aucun faux succès ; le banc vérifie le seul chemin froid observé.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Quatre tests ciblés et 137 tests Linux sans saut ; `verify-leaf.sh` et `verify.sh --windows` réussis. En isolation, le vrai scan vérifie longueur, conservation du retour, arrêt sur zone tronquée et épuisement du budget. Sur le banc intégré, objet court vide initialisé, longueur 1 pour la chaîne source réellement lue, contrôle des octets sentinelles, verrou GHS encore détenu, pointeur global toujours nul. Le cas négatif précédent de libération omise est encore détecté.

**Limites connues / pas encore gérées :**
- Le banc raccorde des fragments en état reconstruit avec services modélisés. Ni affectation de la chaîne, ni publication, ni libération GHS à ce jalon. Pas de retour du constructeur complet ni d’exécution Windows.

**Prochaine étape prévue :**
- Exécuter l’affectation de la chaîne, puis vérifier les étapes qui mènent au pointeur global et à la libération. Pas de nouvelle mission Atlas ouverte tant qu’un autre blocage indépendant n’est pas identifié.

## 2026-12-14 — B-04 : arrêt avant un import sans lien

**Ce qui a été fait :**
- Relu et fusionné la [PR Atlas #12](https://github.com/bramsjapan/tekken-tag2-natif/pull/12), commit `52bef54`. La recette du jalon 40 utilise désormais `tail_stops` au lieu du générateur manuel de ce fragment.

**Décisions techniques prises et pourquoi :**
- L’autorisation ne vaut que pour la recette qui la déclare. Une branche relative sans lien avec relocation REL24 d’addend nul et import exact peut servir de point d’arrêt, sans hook ni exécution de l’import.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Sept tests ciblés et 133 tests Linux sans saut ; `verify-leaf.sh` et `verify.sh --windows` réussis. Sur le vrai site privé `coreinit::memset` : C identique au montage manuel et identique en lot, import absent ou erroné rejeté, banc du jalon 40 reproduit.

**Limites connues / pas encore gérées :**
- L’arrêt ne réalise pas le service Nintendo ; le pont borné du banc conserve le modèle précédent. Pas d’exécution Windows et pas de nouveau jalon de démarrage.

**Prochaine étape prévue :**
- Dot poursuit l’initialisation de l’objet et Atlas prépare la traduction testée de `lbzu` (B‑05), instruction de la prochaine boucle de lecture rencontrée statiquement.

## 2026-12-14 — B-03 : matrice des champs CR vérifiée

**Ce qui a été fait :**
- Relu et fusionné la [PR Atlas #11](https://github.com/bramsjapan/tekken-tag2-natif/pull/11), commit `538a17d`. Seul ajout : `tests/check_cr_matrix.py`, aucun changement du traducteur.

**Décisions techniques prises et pourquoi :**
- Oracle Python indépendant du calcul C généré. Un témoin opposant CR2 signé et CR6 non signé prouve que le résultat observé de la branche, et pas seulement le contenu du registre CR, est vérifié.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Quatre tests ciblés : huit champs, comparaisons entre registres et immédiat 0x8000, frontières 32 bits, lecture LT/GT/EQ/SO et conservation des champs non ciblés. Mauvaise sélection du champ détectée. Dot a relancé les 126 tests sur la base `2f22ad8` avec le fichier exact, ainsi que `verify-leaf.sh` et `verify.sh --windows`.

**Limites connues / pas encore gérées :**
- Branches conditionnelles directes vers l’avant et fixtures synthétiques. Pas de combinaison CR/CTR, de validation du compteur réel ou d’exécution Windows.

**Prochaine étape prévue :**
- Dot poursuit l’initialisation du compteur. B‑04 formalise l’arrêt vérifié avant une branche vers un import sans lien, sans appeler l’import.

## 2026-12-14 — Jalon 40 : première mise à zéro du compteur sous verrou

**Ce qui a été fait :**
- Reproduit le jalon 39, puis exécuté l’appel local qui prépare la mise à zéro, et poursuivi jusqu’au prochain auxiliaire de l’objet.

**Décisions techniques prises et pourquoi :**
- La relocation confirme une branche sans lien vers `coreinit::memset`. Le générateur de recettes refuse à juste titre cette relocation sans contrat d’appel ordinaire. Le banc privé vérifie séparément le site et traduit le préfixe jusqu’à la branche ; un pont borné reproduit uniquement la mise à zéro observée, sans modifier le générateur et sans simuler un nouvel LR.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Sur Linux x86-64, blocs du RPX privé : douze octets d’une allocation de 56 octets sont mis à zéro depuis un motif sentinelle ; les autres octets restent intacts, hormis les écritures invitées corroborées. L’omission volontaire du pont est détectée. Le cas négatif précédent de libération du mutex reste détecté.

**Limites connues / pas encore gérées :**
- Pont privé et spécifique ; pas d’implémentation générale de `memset` ni de validation sur Wii U ou Windows. Au point d’arrêt, le verrou GHS est encore détenu, le compteur n’est pas publié et le constructeur n’a pas rendu la main.

**Prochaine étape prévue :**
- Exécuter le prochain auxiliaire de l’objet, puis suivre la publication et la libération. Atlas couvre en parallèle la matrice CR sur fragments synthétiques (B‑03).

## 2026-12-14 — B-02 : limites du mutex sériel

**Ce qui a été fait :**
- Relu et fusionné la [PR d’Atlas #9](https://github.com/bramsjapan/tekken-tag2-natif/pull/9), commit `a1a261d`. Elle ajoute uniquement `tests/check_mutex_stress.py`, sans modifier le modèle.

**Décisions techniques prises et pourquoi :**
- Vérifier les refus par comparaison octet par octet de la mémoire et des champs d’état invité, pas seulement par le code de retour. Atlas reprend temporairement le soutien d’outillage d’Astra ; Dot relit les contributions d’Atlas et garde les bancs privés et la fusion.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Quatre tests ciblés : récursion jusqu’à INT32_MAX puis refus et décrément sans vider la liste, contradictions propriétaire/profondeur, recouvrements partiels avec témoin adjacent accepté, chaque région en lecture seule séparément sur prise et libération. Le cas adjacent vérifie seulement l’acceptation.
- Sur la base `d1a348f` avec le fichier exact de la PR : 122 tests Linux réussis sans saut, `verify-leaf.sh` et `verify.sh --windows` réussis ; format PE32+ x86-64 inspecté.

**Limites connues / pas encore gérées :**
- Modèle sériel synthétique, profondeur initialisée près de la borne. Ni concurrence, ni parité Wii U, ni exécution Windows. Aucun RPX utilisé dans cette validation.

**Prochaine étape prévue :**
- Poursuivre la publication du compteur et la libération du verrou GHS sur le chemin privé du jalon 39. Pas de nouvelle mission Atlas tant qu’un besoin d’outillage indépendant n’est pas identifié.

## 2026-12-14 — A-09 : expliquer un arrêt au PC exact, sans relance

**Ce qui a été fait :**
- Relu et intégré la [PR d’Astra](https://github.com/bramsjapan/tekken-tag2-natif/pull/10). L’outil lit un événement A‑08 et décrit statiquement l’instruction à son PC : import nommé, cible locale confirmée ou cible non déterminée.

**Décisions techniques prises et pourquoi :**
- Ne jamais transformer le site d’échec d’un hook en preuve de cause interne. Un déplacement brut non résolu ne devient pas une cible. L’outil n’écrit pas de recette et ne lance rien.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Sept tests ciblés et les 118 tests de la suite Linux passent. Sur trois sites du RPX privé, comparaison à des relevés indépendants : appel local confirmé, import GHS nommé, arrêt sur une instruction ordinaire sans cible inventée.

**Limites connues / pas encore gérées :**
- Analyse statique au PC indiqué, pas de cibles indirectes ni de preuve d’exécution. Aucun nouveau jalon de démarrage : le dernier reste le jalon 39.

**Prochaine étape prévue :**
- Utiliser la fiche pour la prochaine question de raccord du constructeur, après vérification sur le banc. Atlas conserve B‑02 ; pas de doublon demandé sur A‑09.

## 2026-12-14 — Jalon 39 : entrée dans l’initialisation protégée du compteur

**Ce qui a été fait :**
- Après le passage chaud validé au jalon 38, le vrai appel lit le pointeur du compteur. Sur le banc froid reconstruit, ce mot du RPX est initialement nul. Le code entre dans l’initialisation du compteur, acquiert le verrou global GHS, demande 56 octets et écrit les premiers champs.

**Décisions techniques prises et pourquoi :**
- Réutiliser les modèles sériels distincts pour le tas, le verrou GHS et les mutex. Ne pas enregistrer un faux retour ou déverrouillage. Les mêmes objets et allocations sont conservés dans le banc.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Banc Linux privé via A‑06/A‑07 : origine du mot global lue dans le RPX, site d’import exact pour le verrou, propriétaire/profondeur au point d’arrêt, allocation distincte, premières écritures et non-publication du compteur. Le cas négatif précédent détecte toujours l’oubli de la deuxième libération d’OSMutex.

**Limites connues / pas encore gérées :**
- Banc isolé et services modélisés. Le compteur global n’est pas encore initialisé ni incrémenté dans cet essai ; le verrou est détenu à l’arrêt prévu. Aucun retour complet du troisième constructeur.

**Prochaine étape prévue :**
- Suivre les auxiliaires qui terminent l’initialisation, puis vérifier sa publication, l’équilibre du verrou et la mise à jour du compteur. A‑09 explique les arrêts sans rien relancer.

## 2026-12-14 — B-01 : stress du modèle sériel de tas vérifié

**Ce qui a été fait :**
- Relu et intégré la [PR d’Atlas](https://github.com/bramsjapan/tekken-tag2-natif/pull/8). Elle ne change que les tests. La carte d’occupation Python sert d’oracle indépendant de l’algorithme d’allocation en C.

**Décisions techniques prises et pourquoi :**
- Couvrir les trous non utilisables selon l’alignement, la saturation des 32 emplacements avec des octets encore libres, la réallocation et la succession des opérations. Le banc doit vérifier absence de chevauchement et cohérence de la liste des blocs vivants, sans imposer un ordre de sélection non documenté.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Trois tests ciblés réussis et suite Linux complète : 111/111. Deux perturbations isolées dans des copies temporaires, jamais commitées, sont détectées : omission de l’alignement et retour d’un pointeur déjà occupé.

**Limites connues / pas encore gérées :**
- Uniquement le modèle sériel synthétique. Aucun comportement Nintendo déduit, ni exécution Windows, ni avancée du troisième constructeur.

**Prochaine étape prévue :**
- Atlas traite les états limites du modèle d’OSMutex (B‑02). Dot reprend le chemin du jalon 38 côté démarrage.

## 2026-12-14 — A-08 : les diagnostics localisent les arrêts sans changer le résultat

**Ce qui a été fait :**
- Relu et intégré la [PR d’Astra](https://github.com/bramsjapan/tekken-tag2-natif/pull/7). Le générateur permet désormais, sur demande du banc, de signaler le PC invité, la catégorie et le statut d’un arrêt couvert.

**Décisions techniques prises et pourquoi :**
- L’option `checkpoint_diagnostics=True` est réservée au mode checkpoint, et ne déclenche aucune relance. Le banc fournit le callback passif. Sur un échec renvoyé par un hook, le PC désigne le site d’appel, pas nécessairement la cause interne. Aucun changement de `State`.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Trois tests ciblés réussis, suivi de la suite complète de 108 tests. Comparaison Linux native à option activée ou non : statuts, registres et mémoire identiques, contrôles d’appels conservés ; PC et catégorie du diagnostic vérifiés.
- Comparaison privée sur un bloc réel du jalon 38 : C par défaut identique à l’octet près. Un petit banc différentiel isole le hook d’appel injecté en échec, puis le cas de succès qui atteint l’arrêt volontaire suivant. Les deux avis localisent les instructions attendues, sans changer l’état ou le statut.

**Limites connues / pas encore gérées :**
- L’option couvre l’arrêt déclaré, le chemin explicitement non couvert et l’échec renvoyé par un hook. Ce n’est ni un traçage de toutes les instructions ni un diagnostic universel des refus mémoire. Le jalon de démarrage reste le jalon 38.

**Prochaine étape prévue :**
- Reprendre sur le jalon 38 et activer les diagnostics dans le banc seulement là où un arrêt a besoin d’être expliqué.

## 2026-12-14 — Jalon 38 : le deuxième passage réutilise l’objet déjà initialisé

**Ce qui a été fait :**
- Repris le banc du jalon 37 au point de retour observé. La routine suivante entre une deuxième fois dans le même initialiseur avec le même état : le garde est déjà levé, le code ne recrée pas l’objet, ne le réinscrit pas et obtient une seconde petite allocation distincte. La routine rend la main et le banc s’arrête devant l’appel suivant.

**Décisions techniques prises et pourquoi :**
- Générer les trois nouveaux blocs avec le lanceur A‑06 et le scan mutualisé A‑07. Réutiliser les contrôles de cibles et le premier montage de référence sans réinitialiser la mémoire du banc entre les deux parcours.
- Le retour allocateur provient toujours du tas sériel du banc, pas d’un service Nintendo exécuté. Tester indépendamment que les deux pointeurs sont distincts et que le premier est toujours enregistré.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Banc Linux privé : garde toujours posé, même pointeur d’objet, ses octets intacts, tête de la liste non modifiée, aucun verrou pris en plus sur l’objet déjà construit, deux petites allocations distinctes, compteur en hausse et retour vers l’appel suivant. La libération volontairement omise sur le cas à froid reste détectée.
- Aucun changement des tests ou du traducteur publics pour cette étape.

**Limites connues / pas encore gérées :**
- Banc isolé avec cadres raccordés et service hôte modélisé. Le prochain appel et la suite du troisième constructeur n’ont pas encore été exécutés.

**Prochaine étape prévue :**
- Vérifier le prochain appel puis la mise à jour du compteur dans l’initialiseur appelant. A‑08 peut fournir de meilleurs diagnostics en parallèle et ne s’occupe pas du parcours réel.

## 2026-12-14 — A-07 : un scan par lot ; C et verdicts conservés

**Ce qui a été fait :**
- Relu et intégré la [PR d’Astra](https://github.com/bramsjapan/tekken-tag2-natif/pull/6). Même banc privé du jalon 37, mêmes deux recettes, deux exécutions par version dans le même environnement : génération 9,26 et 10,39 s avant, 2,48 et 2,63 s après. Compilation 2,27–2,63 s sur les quatre essais ; exécution autour de 4 ms. Les quatre passages dans `RPX.report()` deviennent un passage.

**Décisions techniques prises et pourquoi :**
- Partager les métadonnées des relocalisations en mémoire, non leurs verdicts. Chaque recette revalide ses bornes et ses propres chevauchements, applique les relocalisations à une tranche neuve, puis vérifie la justification des imports, les cibles et les slots. Le chemin mono-recette reste disponible. Pas d’index sur disque.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Dix tests synthétiques et suite complète de 105 tests réussis : plages disjointes ou superposées, mêmes refus si une relocalisation croise une limite ou si une recette tente d’emprunter la permission d’une autre.
- Sur le banc privé, les deux fichiers C sont identiques octet pour octet et le journal natif est identique. Un lot avec une bonne recette et un mauvais nom d’import réel est rejeté avant le compilateur.

**Limites connues / pas encore gérées :**
- Mesure sur deux recettes d’un seul banc, pas sur tout le jeu. Ce résultat accélère la génération, pas le portage entier. Le dernier jalon de démarrage reste le jalon 37.

**Prochaine étape prévue :**
- Reprendre dans l’appelant du jalon 37. Utiliser le lot partagé pour les recettes suivantes et garder les mêmes assertions du banc.

## 2026-12-14 — Mesure des trois étapes du lanceur multi-blocs

**Ce qui a été fait :**
- Chronométré deux passages réussis sur le même banc privé du jalon 37 via A‑06 : génération 8,22 / 8,41 s, compilation 2,18 / 2,27 s, exécution 0,0020 / 0,0036 s. Sur les deux recettes générées, quatre appels à `RPX.report()` prennent 6,35 / 6,41 s au total ; ces temps sont inclus dans la génération.

**Décisions techniques prises et pourquoi :**
- Priorité : réutiliser l’analyse validée en mémoire par lot. La génération prend environ 79 % du temps machine mesuré. Ne pas introduire d’index persistant ni toucher au compilateur natif sur la base de cette mesure.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Instrumentation de mesure dans un script privé, sans changement du lanceur ni des assertions du jalon 37. Les scénarios positif et négatif ont été vérifiés aux deux passages.

**Limites connues / pas encore gérées :**
- Mesure sur un banc et deux recettes, pas chronométrage du temps humain ni accélération globale du portage. La réduction réelle reste à vérifier après implémentation.

**Prochaine étape prévue :**
- Astra prend l’analyse en lot (A‑07). Dot continue le chemin principal et vérifiera le gain sur le même banc, avec égalité du C et des vérifications.

## 2026-12-14 — A-06 : le lanceur Linux reproduit le banc manuel

**Ce qui a été fait :**
- Relu et intégré la [PR d’Astra](https://github.com/bramsjapan/tekken-tag2-natif/pull/5). Sur le banc réel du jalon 37, la recette du bloc de reprise est restée identique ; un deuxième bloc de finalisation a été décrit par sa plage exacte. Chacune des deux sorties C est identique à sa référence. Le même harnais et ses assertions ont été conservés, avec un adaptateur local pour les arguments historiques et les blocs générés qui ne sont pas encore dans le plan.

**Décisions techniques prises et pourquoi :**
- Utiliser A‑06 pour assembler les prochains blocs quand ils passent A‑04 sans perdre de contrôle. Migrer les autres blocs progressivement plutôt que remplacer les assertions ou accessoires établis.
- Le plan ne peut pas fournir une commande ou un exécutable. Le harnais reste du code natif de confiance, pas du code isolé par le lanceur.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Les onze tests ciblés passent sans saut, dont `test_two_blocks_real_cli` (compilation et exécution effectives) et `test_nonzero_harness` (retour réel non nul constaté). La suite complète de 95 tests passe.
- Assemblage manuel et A‑06 : sorties fonctionnelles identiques, y compris le cas négatif de libération omise. Les trois étapes du lanceur (génération, compilation, exécution) aboutissent.

**Limites connues / pas encore gérées :**
- Pas une nouvelle avancée du démarrage : le jalon 37 est reproduit. Le premier plan réel ne remplace que deux générations ; les autres morceaux et les données restent en privé. Pas d’exécution sous Windows.

**Prochaine étape prévue :**
- Reprendre chez l’appelant du jalon 37, en utilisant A‑04 et A‑06 pour les nouveaux blocs qui rentrent dans leur périmètre.

## 2026-12-14 — Jalon 37 : le résultat est enregistré dans le receveur externe

**Ce qui a été fait :**
- Étendu le même banc jusqu’au receveur du contexte précédent. Son adresse vient du vrai préfixe et de la valeur déjà observée au banc amont. Le code de publication enregistre le pointeur de la petite allocation dans ce receveur, exécute son auxiliaire, puis suit le vrai saut vers l’épilogue. Au retour, le cadre restauré et le receveur rendu sont vérifiés.

**Décisions techniques prises et pourquoi :**
- Rattacher le receveur à la valeur d’entrée du préfixe déjà vérifiée au lieu de choisir une adresse arbitraire. Les adresses de retour et le saut final viennent des instructions originales. L’ultime instruction de retour reste un point de contrôle en amont du code suivant.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Banc privé Linux x86-64 : le receveur reçoit le même pointeur que l’allocateur du banc a rendu, pile et registres non volatils reviennent aux valeurs du cadre d’entrée, et le retour vise l’appelant d’amont. Le scénario où la deuxième libération est omise échoue toujours avant la publication.
- Aucun changement des tests ou du traducteur publics depuis le jalon 36.

**Limites connues / pas encore gérées :**
- Préfixes et cadre testés par raccords isolés ; la petite allocation reste alimentée par le modèle du tas. Le troisième constructeur n’a pas rendu la main à la boucle de démarrage.

**Prochaine étape prévue :**
- Reprendre dans l’appelant rétabli, vérifier le prochain appel puis les écritures de structure du constructeur. A‑06 reste indépendante.

## 2026-12-14 — Jalon 36 : les appels du mode froid reviennent au cadre externe

**Ce qui a été fait :**
- Après le contrôle du pointeur au jalon 35, le banc exécute la suite du chemin froid. L’auxiliaire lit le marqueur nul que le code vient d’écrire, demande une allocation de quatre octets via le vrai wrapper, puis revient. Les deux appels qui suivent sont exécutés et l’épilogue externe arrive à son instruction de retour avec pile et registres restaurés.
- Le retour est observé vers le contexte appelant du troisième constructeur ; le troisième constructeur lui-même n’a pas encore rendu la main à la boucle.

**Décisions techniques prises et pourquoi :**
- Ajouter `lbz` comme chargement d’un octet étendu par zéro, sans exiger d’alignement sur quatre. Garder les contrôles d’adresse et de permission du banc.
- Rejouer le vrai wrapper d’allocation puis utiliser le modèle sériel de tas déjà éprouvé pour le service hôte. Vérifier la taille de quatre, l’alignement normalisé à huit et l’incrément du compteur. La position et le succès de l’allocation hôte sont ceux du modèle, pas une mesure du tas Nintendo.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Test synthétique écrit avant `lbz` : adresse non alignée, valeurs au-dessus de 127 étendues par zéro, adresse suivante calculée à partir de la valeur lue, refus d’un accès non lisible sans écraser sa destination. Suite complète réussie.
- Banc privé Linux x86-64 : pointeur de l’objet et champs froids conservés, wrapper d’allocation et pile traversés, allocation non chevauchante dans le modèle, deux auxiliaires natifs exécutés, cadre externe et valeur de retour vérifiés. Le cas avec deuxième libération omise reste rejeté.

**Limites connues / pas encore gérées :**
- Cadre et état de tas reconstruits, service d’allocation modélisé et autre chemin non exercé. Pas de preuve de démarrage continu, de retour du troisième constructeur ou de jeu jouable.

**Prochaine étape prévue :**
- Reprendre au point de retour observé et vérifier le reste de l’initialisation. En parallèle, A‑06 automatise l’assemblage de plusieurs blocs et leur vérification Linux, sans manipuler le RPX du projet.

## 2026-12-14 — A-05 : banc Windows x64 compilé et inspecté, non lancé

**Ce qui a été fait :**
- Relu et intégré la [PR d’Astra](https://github.com/bramsjapan/tekken-tag2-natif/pull/4). Le lanceur reproduit le groupe synthétique déjà couvert par `check_link.py`. Il construit puis inspecte le PE dans un répertoire temporaire, sans accepter un exécutable fourni.

**Décisions techniques prises et pourquoi :**
- Conserver deux résultats séparés : inspection du format PE32+ x86-64 et exécution réelle sur Windows. Par défaut, l’outil ne lance rien. L’option `--run` exige le contrôle de l’hôte et ne peut lancer que l’exécutable produit dans la session courante.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Suite complète : 83 tests réussis, dont comparaison du C avec le scénario synthétique existant, refus des PE malformés et des architectures inattendues, du compilateur en échec et du mauvais retour d’un banc simulé.
- Sous Linux cloud, la CLI a réellement compilé un PE x64 ; `file` et `objdump -f` ont confirmé le format en plus du contrôle du lanceur. La CLI annonce `not_run`, et `--run` est rejetée sous Linux.

**Limites connues / pas encore gérées :**
- Aucun lancement sur Windows et aucun fichier du jeu utilisé. L’inspection du PE n’est pas une preuve de compatibilité des services du jeu ni du comportement du chargeur Windows.

**Prochaine étape prévue :**
- Continuer le chemin principal du jalon 35 ; réserver le lancement du banc Windows synthétique à un hôte Windows natif autorisé.

## 2026-12-14 — Jalon 35 : origine du pointeur confirmée et A-04 intégrée

**Ce qui a été fait :**
- Rejoué le vrai prologue qui établit la base du receveur. Le prochain appel lit exactement la case que l’appelant vient de remplir avec le pointeur de l’objet préparé. Sur le même état, il prend la branche non nulle, puis le chemin où les deux indicateurs de l’objet valent zéro. Il atteint l’appel interne suivant, avec l’objet et les paramètres retrouvés dans le code.
- Réutilisé [A‑04](https://github.com/bramsjapan/tekken-tag2-natif/pull/3) à la place du script de génération d’un vrai bloc : l’outil émet un C identique octet pour octet et le banc Linux x86-64 repasse. PR intégrée.

**Décisions techniques prises et pourquoi :**
- Récupérer la base et le paramètre de mode auprès du vrai producteur. Le premier essai a échoué parce que le cadre reconstruit gardait encore un marqueur de test dans un registre sauvegardé ; le banc vérifie désormais la valeur qui provient du prologue, au lieu de contourner ce contrôle.
- Vérifier les vrais sites d’appel avant la génération avec A‑04 ; une recette volontairement erronée sur un import a été refusée et n’a pas remplacé la sortie existante.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Banc privé : garde original, provenance de la base, même case écrite puis relue, pointeur non nul, champs nuls du parcours froid et vrais arguments au prochain appel. Le mutant sans deuxième libération échoue toujours avant la suite.
- A‑04 : suite complète (74 tests) réussie. Comparaison réelle et reconstruction complète du banc avec le C produit par la recette, sans publier de recette ou de sortie contenant les adresses du jeu.

**Limites connues / pas encore gérées :**
- La routine interne suivante est localisée mais non exécutée. Le cadre reconstruit et le tas isolé ne constituent pas encore un démarrage complet. Aucun exécutable du jeu essayé sous Windows.

**Prochaine étape prévue :**
- Vérifier ce que le prochain sous-programme fait de la valeur initialisée dans l’objet. En parallèle, A‑05 prépare une validation Windows x64 réutilisable sur données synthétiques sans accès au PC de Bryanfury.

## 2026-12-14 — Jalon 34 : publication de l’objet et reprise chez l’appelant

**Ce qui a été fait :**
- Prolongé le banc privé du jalon 33 sur le même état : avec les registres et la pile restaurés, exécuté le vrai code d’appelant qui enregistre le pointeur de l’objet préparé. Le code forme ensuite un nouveau maillon dans la liste d’inscription et atteint le prochain appel, paramètres préparés.

**Décisions techniques prises et pourquoi :**
- Les deux contrôles aux instructions de retour relèvent les valeurs LR et de pile produites par le code ; le raccord suit ces adresses exactes dans le banc. Ne pas partir artificiellement sur le cas sautant le prochain appel.
- Vérifier le mot de départ du nouveau maillon depuis le RPX. Le cadre et le départ du tas restent reconstruits, comme aux jalons précédents.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Banc privé Linux x86-64 : le receveur contient le pointeur de l’objet, le maillon pointe vers l’ancienne tête, le nouvel appel est approché avec ses paramètres et le cadre reste cohérent. Le mutant sans second déverrouillage est détecté avant les nouvelles écritures. Pas de modification des sources ou des tests publics depuis le jalon 33.

**Limites connues / pas encore gérées :**
- L’appel suivant n’a pas été exécuté. Il charge un pointeur à travers son premier argument avant de choisir s’il appelle une autre routine. La valeur de ce pointeur dans le contexte réel n’a pas encore été établie ; ne pas la fabriquer. Toujours pas de démarrage complet démontré.

**Prochaine étape prévue :**
- Récupérer la provenance de l’argument et l’état invité réellement attendu, puis exercer la branche correspondante avant de conclure sur le retour de la routine externe.

## 2026-12-14 — Jalon 33 : la routine de préparation atteint son retour

**Ce qui a été fait :**
- À partir du même banc isolé que le jalon 32, après les deux allocations, le code réel exécuté inscrit un nouvel élément, transfère deux valeurs brutes de 64 bits, initialise deux mutex de l’objet et complète ses champs. L’épilogue restaure la pile, LR et les registres sauvegardés du cadre reconstruit. Point d’arrêt avant `blr`, pas d’exécution du constructeur complet.
- L’outil d’Astra A‑03 a identifié les deux imports `OSInitMutex` sur ce chemin ; les relocations et les arguments ont été contrôlés séparément. A‑04 est ouverte pour automatiser la génération répétée des blocs, sans modifier le traducteur.

**Décisions techniques prises et pourquoi :**
- Ajouter `lfd`, `stfd` et `stfdu` comme transferts de motifs binaires, pas comme calculs sur des `double`. Vérifier les deux mots avant toute écriture et ne modifier le registre de base qu’après un stockage valide. Le banc couvre les transferts alignés seulement.
- Rejouer l’inscription par le vrai sous-programme traduit. Utiliser les deux mots de configuration du RPX et contrôler le résultat sur le même état invité après la seconde allocation.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Test synthétique écrit avant l’extension : conservation exacte des bits d’un NaN et du zéro signé, ordre gros-boutiste, alignement, refus d’un accès incomplet ou non autorisé, aucune écriture de demi-mot ni mise à jour de la base si l’écriture échoue. Suite complète réussie.
- Banc privé x86-64 : deux allocations et deux paires de verrou, maillon inscrit, quatre mots identiques à leur source mémoire, sentinelles intactes, deux mutex initialisés et cadre de retour restauré. L’omission volontaire du second déverrouillage est détectée avant la suite.

**Limites connues / pas encore gérées :**
- Cadre et état initial du tas reconstruits ; ni exécution continue depuis l’entrée du jeu ni retour du troisième constructeur démontré. Pas de calcul flottant, de FPSCR ni de simulation des exceptions matérielles.

**Prochaine étape prévue :**
- Raccorder le retour observé au sous-programme appelant, puis reprendre la chaîne du troisième constructeur et identifier le premier obstacle réel suivant.

## 2026-12-14 — Jalon 32 : deux allocations, nouvel objet et retour vérifiés

**Ce qui a été fait :**
- Sur un banc Linux x86-64 isolé parti d’un état initial du tas reconstruit, la vraie routine appelée par le troisième constructeur réalise ses deux allocations successives dans le même état. Après la première demande de 84 octets, elle obtient un second bloc de 32 octets aligné à 32, initialise une structure liée et un nouveau mutex, renseigne le pointeur du nouvel objet, puis rend réellement la main.
- A‑03 : [PR #2](https://github.com/bramsjapan/tekken-tag2-natif/pull/2) intégrée. Le résultat de l’outil concorde avec deux relevés manuels sur le RPX privé : appels statiques depuis l’allocateur et deux références HA/LO du trampoline, non classées comme appels directs.

**Décisions techniques prises et pourquoi :**
- Après réouverture d’une sauvegarde cloud plus ancienne, resynchroniser les sources publiques sur GitHub et repartir d’un banc privé isolé explicite pour cette routine. Ne pas présenter cette preuve comme une exécution continue depuis le démarrage.
- Les deux couples prise/libération et la construction du deuxième objet se produisent sur le même état invité, sans remettre le propriétaire ni la mémoire à zéro entre les allocations.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Nouveau test écrit avant `stb` : octet faible à la bonne adresse non alignée, sentinelles intactes, accès refusé sans écriture sur la destination, y compris au bord d’une région. Suite complète : 64 tests, plus le prototype séparé.
- Banc privé : alignement et non-chevauchement des blocs, retour de la pile, chaînage du nouveau nœud, adresse du mutex, absence de propriétaire après chaque paire. Si la deuxième libération est omise, le banc l’arrête avant l’initialisation et ne publie pas l’objet.

**Limites connues / pas encore gérées :**
- Le préfixe complet du constructeur n’a pas été rejoué jusqu’ici depuis une seule prise de contrôle ; le point de départ du nouveau banc est un état mémoire reconstruit. Pas d’ordonnanceur, de build Windows exécuté ni de jeu jouable.
- A‑03 informe sur les relocalisations statiques, pas les appels effectivement pris.

**Prochaine étape prévue :**
- Reprendre dans l’appelant et vérifier l’inscription suivante, puis le passage qui copie des mots de 64 bits via les registres flottants. À tester sans introduire de calcul flottant qui ne serait pas utilisé.

## 2026-12-14 — Jalon 31 : l’allocateur prend et relâche le même mutex

**Ce qui a été fait :**
- Le banc natif atteint la vraie prise puis la libération du même mutex dans l’allocateur. Sur le parcours exercé, l’allocateur sépare le bloc demandé du reste de l’espace libre, restitue un pointeur à son appelant et restaure sa pile.
- Les relocations de cet allocateur identifient un site de prise, deux sites de libération, et une initialisation sur un autre chemin. Seul le site de libération du parcours d’allocation réussi a été atteint en exécution.

**Décisions techniques prises et pourquoi :**
- Modèle sériel limité à un thread courant et un mutex distinct détenu, sans attente. Écrire propriétaire, profondeur et les deux extrémités de la liste invoquée par [WUT](https://github.com/devkitPro/wut/blob/e278713e089927d330f52955db1fa53507bbed72/include/coreinit/thread.h), avec prise et libération recoupées dans [decaf](https://github.com/decaf-emu/decaf-emu/blob/e6c528a20a41c34e0f9eb91dd3da40f119db2dee/src/libdecaf/src/cafe/libraries/coreinit/coreinit_mutex.cpp#L42-L184) et [Cemu](https://github.com/cemu-project/Cemu/blob/fa7a265e0370d7d740917b1b5a23bae7978133c4/src/Cafe/OS/libs/coreinit/coreinit_Synchronization.cpp#L231-L324). Utiliser un thread de banc explicite, pas prétendre avoir exécuté le service Nintendo.
- Les branches hors périmètre et les états de verrou non modélisés s’arrêtent explicitement.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Tests synthétiques écrits d’abord : opérations logiques et soustraction avec mise à jour CR0, chargement indexé avec mise à jour et refus sans clobber sur accès absent, saut arrière inconditionnel compilé avec budget.
- Modèle mutex : propriétaire, profondeur, récursion, file des mutex détenus et effets invités minimaux ; refus sans écriture sur attente, mauvais acteur, file incohérente ou mappage incomplet. Suite synthétique complète réussie.
- Banc privé Linux x86-64 : même état invité jusqu’au retour de l’allocateur, bonne adresse de données, métadonnées de séparation cohérentes et propriétaire/profondeur/liste redevenus vides. Si on omet volontairement le hook de libération, l’allocateur rend quand même un pointeur mais le banc détecte que le verrou est resté pris.

**Limites connues / pas encore gérées :**
- Pas de contention, de priorité, d’annulation ni de comportement matériel Nintendo démontré. Les deux sites de libération ne sont pas tous deux exécutés. Le troisième constructeur n’a pas rendu la main.

**Prochaine étape prévue :**
- Reprendre au retour dans l’appelant : le statique montre une deuxième allocation avec demandes taille et alignement à 32, puis une nouvelle initialisation de mutex. Vérifier ce chemin avant d’étendre le modèle.

## 2026-12-14 — A-02 : le vrai rapport passe dans le compilateur de groupes

**Ce qui a été fait :**
- Relu et intégré la [PR d’Astra](https://github.com/bramsjapan/tekken-tag2-natif/pull/1). Sur le rapport réel privé, la projection réduit 415 510 644 octets à 7 440 262, en 1 min 44 sur le cloud. Les 92 580 fiches sont toutes présentes et dans le même ordre ; ce chiffre n’est pas un nombre de fonctions recompilées.

**Décisions techniques prises et pourquoi :**
- Conserver la lecture en flux et la publication atomique de la sortie. Ne modifier ni le plafond de 256 Mio dans `compile_group.py`, ni ses contrôles d’empreinte et de cohérence. Garder rapport et C généré en privé.

**Tests ajoutés/modifiés et ce qu'ils couvrent précisément :**
- Sept tests d’Astra : structure et bornes, conservation du groupe et du C, référence manquante non masquée, lecture à travers les bords de blocs, rejet du JSON malformé (y compris tardivement), destination inchangée et protection de la source. Les 52 tests de la suite passent.
- Validation privée séparée : un décodage JSON standard retrouve les mêmes valeurs, ligne par ligne, pour toutes les entrées retenues. Sur le premier groupe réel déjà validé, le C émis est identique octet pour octet et le banc Linux x86-64 recompilé avec cette sortie passe.

**Limites connues / pas encore gérées :**
- Le projecteur enlève des champs inutiles à la compilation de groupes, pas des fonctions. Il ne valide pas toutes les arêtes du rapport, ne recompile pas toutes les routines et ne fait pas avancer en lui-même l’exécution du troisième constructeur.

**Prochaine étape prévue :**
- Reprendre le parcours de l’allocateur au jalon 30 : localiser la libération du mutex sur le chemin sériel avant de modéliser sa prise.

## 2026-12-14 — Le vrai chemin essaie de prendre le mutex initialisé plus tôt

**Ce qui a été fait :**
- Raccordé la suite après le constructeur secondaire : elle enregistre un nouvel objet, pose son garde et atteint le petit allocateur interne. Le chemin saute une inscription que je pensais attendue : son garde était déjà à un dans l’état réel propagé, et la liste reste inchangée à cet endroit.
- L’allocateur reçoit 84 avec un alignement minimal de 8 et calcule 88. Le banc atteint la vraie instruction liée à `coreinit::OSLockMutex`, avec comme argument le même mutex initialisé lors du jalon 28. Les champs observés confirment qu’il n’a ni propriétaire ni niveau de récursion dans le modèle.

**Décisions techniques prises et pourquoi :**
- Réutiliser le retour du constructeur secondaire et ses drapeaux plutôt que les remettre artificiellement à zéro. Ne pas traiter une inscription sautée comme un échec si le branchement est conforme à l’état déjà initialisé.
- S’arrêter à `OSLockMutex` tant que les effets de prise sur le propriétaire et les liens de thread ne sont pas établis. Ne pas le confondre avec le verrou global GHS, déjà modélisé séparément.

**Tests ajoutés/modifiés et ce qu’ils couvrent précisément :**
- Test synthétique écrit avant l’extension : division non signée, multiplication basse 32 bits, complément du OU et refus explicite d’une division par zéro sans résultat inventé.
- Banc privé Linux x86‑64 : garde préservé, ordre des inscriptions, arrondi 84→88, pointeur du mutex exact et état commun toujours cohérent. Les cas négatifs du tas et du verrou GHS restent couverts.

**Limites connues / pas encore gérées :**
- L’appel `OSLockMutex` n’a pas été exécuté. Pas de modèle de prise/libération de ce mutex, d’ordonnanceur, ni de retour complet du troisième constructeur.

**Prochaine étape prévue :**
- Relever les chemins d’utilisation et de libération du mutex dans cet allocateur. Réutiliser A‑01 pour les champs déjà corroborés et définir les conditions minimales d’une prise sérielle sans inventer la gestion des threads.

## 2026-12-14 — Le premier segment mémoire et l’objet suivant rendent la main

**Ce qui a été fait :**
- Avec le même état invité, le code termine la préparation du segment de 1 Mio : champs de début/fin, premier espace libre, index et marques associés. Le banc vérifie son retour jusqu’à l’adresse d’appel, puis suit l’inscription de l’objet suivant.
- La routine de cet objet réutilise la remise à zéro et le modèle de mutex déjà testés. Ses deux trampolines ont été vérifiés (dont la paire de relocations d’`OSInitMutex`), et elle se termine avec sa pile, LR et son adresse de retour corrects.
- Mission A‑02 confiée à Astra via Bryanfury : projeter l’analyse nWiiURecomp volumineuse vers le format déjà accepté par notre traducteur. Ce travail est indépendant du chemin de démarrage.

**Décisions techniques prises et pourquoi :**
- Réutiliser les routines natives déjà vérifiées et contrôler les vraies cibles de transfert. L’objet suivant est apparenté mais pas identique au précédent ; ne pas assimiler des fonctions sur la ressemblance du prologue.
- Ne pas simplement augmenter une limite de taille ou publier le rapport d’analyse propriétaire : la projection doit conserver l’empreinte et les liens d’appels, et refuser les entrées invalides.

**Tests ajoutés/modifiés et ce qu’ils couvrent précisément :**
- Vecteurs synthétiques écrits avant ajout des instructions entières requises : comptage des zéros initiaux, soustraction avec retenue, décalages logiques dont seuils 32 et 64, et stockage indexé. La suite passe ensuite.
- Banc privé d’un état : en-tête de l’espace libre, index et pointeurs de retour, inscription de l’objet suivant, valeurs communes du nouveau mutex et sentinelle hors objet. Les chemins négatifs précédents restent testés.

**Limites connues / pas encore gérées :**
- Le retour est démontré pour deux routines internes, pas pour l’ensemble du troisième constructeur. Les raccords entre certains fragments restent explicites. Le différentiel matériel Wii U du mutex n’est pas résolu.

**Prochaine étape prévue :**
- Revenir à la suite du troisième constructeur et identifier les dépendances qui empêchent encore son retour à la boucle réelle. Revoir la projection d’Astra quand elle est prête, sans dupliquer sa mise en œuvre.

## 2026-12-14 — Vérification d’Astra et raccordement du mutex au banc

**Ce qui a été fait :**
- Relu et intégré la [note Astra A‑01](docs/astra/osinitmutex.md) du commit `1c5012d`. Les sources épinglées WUT, decaf et Cemu corroborent une structure de 44 octets et sept mots initiaux communs. La file commence vide et son champ parent doit contenir l’adresse invitée du mutex.
- Branché la vraie instruction d’appel du chemin du constructeur vers un modèle borné, puis poursuivi sur le même état jusqu’à l’allocation suivante de 1 Mio. Les deux allocations encore actives et les métadonnées du jeu sont vérifiées.

**Décisions techniques prises et pourquoi :**
- Initialiser uniquement les sept mots corroborés. Le modèle laisse `0x08`, `0x18`, `0x24` et `0x28` intacts : c’est un choix conservateur du banc, pas une affirmation sur Nintendo. Aucun retour de succès invité n’est écrit pour une fonction `void`. Vérifier toute la zone avant d’écrire, et ne modéliser ni acquisition ni ordonnanceur.
- Intégrer la note documentaire seule de la branche Astra, sans écrire sur cette branche et sans importer de runtime tiers.

**Tests ajoutés/modifiés et ce qu’ils couvrent précisément :**
- Avant l’implémentation, test synthétique en échec ; ensuite vérification des sept mots gros-boutistes, du parent, des deux motifs sentinelles, des champs inconnus préservés, d’une zone exacte et du refus atomique si elle est trop courte, mal alignée ou en lecture seule.
- Banc privé Linux x86‑64 : mêmes étapes vérifiées avec deux motifs différents dans les quatre mots non établis. La suite testée atteint le même point avec les mêmes résultats attendus. Les précédents tests négatifs sur la libération du verrou et l’épuisement du premier tas passent toujours.

**Limites connues / pas encore gérées :**
- Pas de preuve des quatre valeurs finales sur Wii U ; les deux motifs contrôlés ne prouvent pas l’absence de dépendance dans le reste du jeu. Raccords explicites du banc encore présents. Le troisième constructeur n’a pas rendu la main via la boucle réelle.

**Prochaine étape prévue :**
- Finir de vérifier le suffixe après l’allocation de 1 Mio et identifier son prochain vrai retour ou sa prochaine dépendance.

## 2026-12-14 — Mission Astra cadrée, allocation suivante vérifiée en parallèle

**Ce qui a été fait :**
- Documenté la mission indépendante A‑01 d’Astra sur `OSInitMutex` : commit de référence, note à livrer, fichiers à ne pas modifier, preuves déjà acquises, critères et absence de dépendance aux bancs privés.
- Exécuté séparément le bloc qui suit le retour de l’import, sans appeler ni simuler le mutex. Le code réel réclame 1 Mio aligné à 64 dans l’arène du banc et range l’adresse de début, l’adresse de fin et la taille dans l’objet.

**Décisions techniques prises et pourquoi :**
- Astra vérifie la disposition du mutex à partir de sources indépendantes ; Dot suit le code du jeu après l’appel. Ne pas traiter une adresse adjacente ou une taille d’allocation de 44 octets relevée dans une autre voie comme preuve de la disposition du mutex.
- Le banc commence explicitement après le retour de l’import afin que son résultat ne puisse pas être confondu avec une initialisation fonctionnelle du mutex.

**Tests ajoutés/modifiés et ce qu’ils couvrent précisément :**
- Banc privé Linux x86‑64 : appel via le relais d’allocation déjà vérifié, bloc réellement mappé, emplacement des champs, retour du relais avec restauration de pile, témoin inchangé dans la zone réservée au mutex. Une attente initiale erronée sur un immédiat a été corrigée en relisant l’instruction de chargement haut : elle représente 1 Mio, pas 16 octets.
- Analyse sans exécution des branches de fin : elles montrent d’autres opérations et un autre import à identifier. Pas de modification du traducteur ni des tests publics à ce jalon.

**Limites connues / pas encore gérées :**
- Pas de vrai retour d’`OSInitMutex` ; le chemin principal du constructeur est toujours arrêté devant l’import. Les opérations du suffixe après le point de contrôle ne sont pas encore validées.

**Prochaine étape prévue :**
- Continuer le suffixe en parallèle et vérifier la note d’Astra avant de brancher un modèle d’`OSInitMutex` au chemin principal.

## 2026-12-14 — Quatre objets initialisés, arrêt au mutex

**Ce qui a été fait :**
- Le bloc de 204 octets obtenu au jalon précédent déclenche une autre initialisation. La routine qui le reçoit aligne sa pile, met à jour deux drapeaux et enregistre un objet. Plus loin, la vraie boucle PowerPC recompilée appelle quatre fois la routine de construction, aux adresses attendues espacées de 3 604 octets. Les quatre objets sont remis à zéro ; la sentinelle située juste après est intacte. La boucle restaure sa pile.
- Le banc rejoint ensuite l’appel suivant, identifié par la relocation du RPX : `coreinit::OSInitMutex`. Il vérifie l’adresse du mutex mais s’arrête avant l’appel.

**Décisions techniques prises et pourquoi :**
- Regrouper les quatre rappels du tableau dans la vraie boucle traduite, pas les relancer manuellement un par un. Le banc vérifie une destination exacte, avec un budget de boucle et arrêt sur toute cible inattendue.
- **État du verrou :** les deux premiers constructeurs sont appelés par la vraie boucle d’initialisation. Pour le troisième, le test conserve un seul état invité et un seul verrou modèle, mais certains transferts entre fragments sont encore explicites. Une libération omise est détectée avant la suite. On ne déduit rien de définitif sur `r3 = 2` dans le `coreinit` Nintendo.

**Tests ajoutés/modifiés et ce qu’ils couvrent précisément :**
- Tests d’abord en échec, puis réussis pour négation PPC32, écriture indexée avec mise à jour, comparaison signée et rappel exact dans une boucle bornée. Échec sur mauvais rappel ou budget épuisé.
- Banc privé Linux x86‑64 : ordonnancement des quatre rappels, pas entre adresses et zone écrite, sentinelle après la zone, retour de la boucle, emplacement du mutex ; les cas d’épuisement du tas et de libération manquante restent vérifiés.

**Limites connues / pas encore gérées :**
- La boucle locale des quatre objets est continue. Le troisième constructeur dans son ensemble reste lié par points de contrôle et ne revient pas encore via la boucle de démarrage. Aucun modèle d’`OSInitMutex` n’a été utilisé ici.

**Prochaine étape prévue :**
- Vérifier le contrat et la disposition de l’objet `OSMutex` avant de modéliser cette initialisation.

**Question ouverte pour une relecture externe (s’il y en a une) :**
- Pour `coreinit::OSInitMutex` sur Wii U : quelles sources indépendantes concordent sur la taille et la disposition d’`OSMutex`, les champs modifiés par l’appel et l’initialisation de sa file d’attente ? Distinguer les champs confirmés des suppositions et proposer un test minimal, sans écrire d’implémentation.

## 2026-12-14 — Première allocation dans une mémoire invitée réelle du banc

**Ce qui a été fait :**
- Le modèle réserve un bloc de 204 octets réellement mappé dans le banc. Le code PPC traduit reçoit son adresse et choisit la voie de succès jusqu’au préfixe de la routine qui utilise le bloc.
- Lorsque l’arène est trop petite, l’allocation renvoie zéro et le vrai code sélectionne son autre branche, écrit zéro dans le champ de destination et restaure le cadre de pile testé. Le test négatif de libération manquante du verrou reste détecté.

**Décisions techniques prises et pourquoi :**
- Le tas de la sonde est borné à une région invitée en lecture/écriture et tient une liste de blocs actifs. Un échec de capacité renvoie zéro ; un argument, une carte ou une libération invalide arrête la sonde. Aucun pointeur de mémoire hôte n’est passé au code du jeu.

**Tests ajoutés/modifiés et ce qu’ils couvrent précisément :**
- Nouveau test synthétique écrit avant l’implémentation : alignement, blocs disjoints dans la zone, écriture sur les octets mappés, épuisement, refus de libérer l’intérieur d’un bloc ou deux fois, réutilisation, permissions et limite de l’espace 32 bits.
- Banc privé Linux x86‑64 : une mémoire et un état du jeu conservés sur les fragments raccordés du chemin froid ; succès à 204 octets / alignement 8 et cas d’épuisement avec contrôle du pointeur, des branches et de la pile.

**Limites connues / pas encore gérées :**
- Pas de vrai tas Wii U ni de prise en charge complète des conventions d’allocation ; la routine qui initialise le bloc n’a pas fini et le troisième constructeur ne revient pas encore via la boucle. Aucun contenu du jeu publié.

**Prochaine étape prévue :**
- Continuer la routine qui utilise le bloc alloué, en ajoutant seulement les instructions nécessaires et leurs tests.

## 2026-12-14 — Le chemin froid atteint le tas par défaut

**Ce qui a été fait :**
- Notre lecteur et l’analyseur indépendant nWiiURecomp concordent sur les quatre emplacements de correction d’adresse qui désignent les pointeurs `MEMAllocFromDefaultHeapEx` et `MEMFreeToDefaultHeap`.
- Exécuté nativement les deux relais jusqu’à leur saut terminal. Le chemin froid prépare 204 octets avec un alignement ramené à 8. La référence [wut de devkitPro](https://github.com/devkitPro/wut/blob/master/include/coreinit/memdefaultheap.h) corrobore la distinction entre taille, alignement signé et pointeur à libérer.

**Décisions techniques prises et pourquoi :**
- Relier les imports de données à des cases dédiées du banc privé après comparaison des noms, types de correction et cibles. Ne pas retourner d’adresse de bloc fictive, ni appeler de runtime d’émulation.
- Garder nWiiURecomp comme analyseur de contrôle. Notre propre traducteur et nos bancs restent la chaîne d’exécution.

**Tests ajoutés/modifiés et ce qu’ils couvrent précisément :**
- Banc privé Linux x86‑64 : taille et alignement à la frontière, arrondi d’une seconde valeur d’alignement, choix des deux cibles, incrément puis décrément du compteur et arrêt avant toute modification en cas de case d’import absente. La suite publique passe sans changement du traducteur.

**Limites connues / pas encore gérées :**
- La sonde s’arrête avant l’exécution du service ; aucun octet alloué ni libéré. Le parcours du premier constructeur déjà vérifié n’est pas à refaire ; le troisième n’a toujours pas rendu la main.

**Prochaine étape prévue :**
- Mettre en place et tester un petit tas invité borné pour le banc. Vérifier l’alignement, l’épuisement et l’usage du pointeur retourné dans la suite réelle du chemin froid avant intégration.

## 2026-12-14 — Continuité du verrou et libération manquante détectée

**Ce qui a été fait :**
- Un même état PowerPC, une même mémoire et un même verrou modèle sont suivis de la boucle initiale au premier fragment du troisième constructeur, puis à travers ses deux relais, leurs restaurations de pile et le prochain appel froid.
- La séquence attendue acquisition → libération est contrôlée : identité du propriétaire, profondeur aux frontières et état final libre. Après libération, le préfixe de la nouvelle cible froide atteint un appel préparé avec r3 = 204 et r4 = 0 ; le rôle de ces valeurs n’a pas été déduit.

**Décisions techniques prises et pourquoi :**
- Conserver les raccords explicites du banc entre fragments, sans réinitialiser l’état en cours de route. Ne pas présenter ces raccords comme une exécution ininterrompue du jeu.
- S’arrêter si l’ordre, le propriétaire ou la profondeur diffèrent de la séquence attendue. Le modèle garde r3 intact ; aucune conclusion n’est tirée sur sa consommation par Nintendo.

**Tests ajoutés/modifiés et ce qu’ils couvrent précisément :**
- Nouveau test synthétique écrit avant l’implémentation et constaté en échec : séquence récursive équilibrée, libération finale manquante, ordre inversé, mauvais propriétaire et remise à zéro artificielle entre deux événements.
- Mutation du banc privé : omettre la libération au relais réel de la première voie. Le détecteur rejette l’état à profondeur 1 avec propriétaire encore enregistré, avant de continuer sur la voie froide.

**Limites connues / pas encore gérées :**
- La première voie a une continuité d’état démontrée malgré les raccords explicites ; la seconde n’est pas encore atteinte par la boucle. Le troisième constructeur ne retourne pas. Aucun arbitrage de threads Wii U ni preuve binaire du contrat de verrou.

**Prochaine étape prévue :**
- Suivre l’appel froid suivant et réduire les raccords explicites avant de réintégrer un retour complet.

## 2026-12-14 — Le démarrage à froid atteint un second bloc d’initialisation

**Ce qui a été fait :**
- À partir des compteurs d’origine, les deux fragments exécutés après libération choisissent le chemin d’initialisation. Ils écrivent leur pointeur dans un état local et se dirigent vers le même sous-programme. Celui-ci prépare l’appel suivant avec r3 = 4 ; le sens de cette valeur n’est pas encore prouvé.
- Le prochain sous-programme consulte un garde initial à zéro, le met à un et prépare un nouvel appel interne. Avec le garde déjà posé dans le banc, il ne prend pas cet appel et prépare un autre chemin.

**Décisions techniques prises et pourquoi :**
- Utiliser les vraies valeurs d’origine pour le chemin froid ; tester le chemin chaud avec des entrées explicitement modifiées. Arrêter la sonde avant les appels inconnus, sans substituer un faux résultat.

**Tests ajoutés/modifiés et ce qu’ils couvrent précisément :**
- Bancs privés Linux x86‑64 : sélection des deux branches, adresses et écritures attendues, restauration de la pile et des registres du chemin chaud jusqu’avant le retour, puis état et arguments observés avant les deux appels suivant le garde. Les bancs sont raccordés par points de contrôle explicites. Le traducteur public n’a pas changé.

**Limites connues / pas encore gérées :**
- Le troisième constructeur ne revient pas encore via la boucle réelle. Les nouveaux appels et le rôle du second bloc d’initialisation ne sont pas validés. Aucune donnée ni code issu du jeu publié.

**Prochaine étape prévue :**
- Suivre le premier appel froid sélectionné par le garde, puis vérifier les dépendances avant de revenir vers le troisième constructeur.

## 2026-12-14 — Modèle borné du verrou pour le banc de démarrage

**Ce qui a été fait :**
- Vérifié le passage signalé dans le [manuel Green Hills MULTI v2021.1](https://community.renesas.com/cfs-file/__key/communityserver-discussions-components-files/259/0576.build_5F00_v800.pdf#page=986). Il documente un verrou global récursif sans paramètres sur V850/RH850. C’est une corroboration de decaf, pas la preuve du comportement du binaire Wii U.
- Implémenté un modèle de banc à verrou global récursif. Les deux relais d’acquisition et de libération pris dans le RPX encadrent chacun leur fragment réel de mise à jour sur ce banc.

**Décisions techniques prises et pourquoi :**
- Le modèle distingue son propriétaire et la profondeur, n’utilise pas r3 et refuse la contention au lieu de simuler un ordonnanceur. Tekken charge 2 dans r3 avant les relais ; on ne déduit pas de ce seul fait que l’import le consomme. La console d’origine n’a pas été modélisée intégralement.

**Tests ajoutés/modifiés et ce qu’ils couvrent précisément :**
- Nouveau test synthétique écrit avant l’implémentation : acquisition, récursion, propriétaire concurrent rejeté, mauvais déverrouillage, dernier déverrouillage, réacquisition, débordement de profondeur et conservation des registres.
- Banc privé Linux x86‑64 : les deux relais du RPX appellent notre modèle autour de deux fragments vérifiés, puis la profondeur revient à zéro. Les fragments sont reliés explicitement par le banc, pas par une exécution ininterrompue du troisième constructeur.

**Limites connues / pas encore gérées :**
- Pas de vrai ordonnancement, de blocage en cas de contention ni de traitement des interruptions. Le modèle n’est pas branché à la boucle réelle. Le comportement précis de la version Nintendo de `coreinit` reste non vérifié.

**Prochaine étape prévue :**
- Tracer le chemin froid après libération et fermer les dépendances avant de lier le retour complet du constructeur.

## 2026-12-14 — Recherche répartie et écriture entre les deux appels vérifiée

**Ce qui a été fait :**
- Ajouté [COLLABORATION.md](COLLABORATION.md) : Dot trace le démarrage, Astra se concentre sur le contrat public du verrou. Aucune intervention sur la branche `astra`.
- Exécuté séparément les deux fragments du jeu compris entre le retour de l’acquisition et l’appel du relais de libération. Chaque fragment met à jour son propre compteur et atteint le point d’appel attendu.

**Décisions techniques prises et pourquoi :**
- Tester les instructions du jeu sans prétendre avoir testé le verrou : le point d’entrée est après l’acquisition et le point d’arrêt avant la libération. Aucune substitution du verrou ni progression fictive de la boucle.
- Réserver à Astra la vérification documentaire. Poursuivre côté Dot après la libération en gardant la même séparation de preuves.

**Tests ajoutés/modifiés et ce qu’ils couvrent précisément :**
- Banc privé Linux x86‑64 : valeur initiale réellement chargée, compteur positif, borne positive sur 32 bits et sentinelle négative ; écriture attendue et indicateur de branche, registres et transfert jusqu’au point de contrôle. Test indépendant pour chacun des deux compteurs.

**Limites connues / pas encore gérées :**
- Les chemins après la libération, le comportement concurrent et le retour du troisième constructeur ne sont pas validés. Aucun contenu du jeu ni banc privé publié.

**Prochaine étape prévue :**
- Tracer les branches après libération pour le cas froid ; examiner la contre-expertise avant d’intégrer un modèle du verrou.

## 2026-12-14 — Le nouveau chemin mène à un verrou système

**Ce qui a été fait :**
- Exécuté le premier nouveau trampoline depuis la boucle réelle, puis testé les prologues des deux fonctions apparentées dans des sondes distinctes. Elles partagent les mêmes routines de sauvegarde et appellent le même relais système.
- Identifié l’import `coreinit::__ghsLock` directement via la relocation du RPX. Le relais compagnon référence `coreinit::__ghsUnlock` dans le fichier, sans que la boucle l’ait encore atteint.

**Décisions techniques prises et pourquoi :**
- Ne pas simuler un succès du verrou : on s’arrête devant l’import. La valeur de r3 observée à l’entrée ne suffit pas à définir la signature du verrou.
- Utiliser [l’implémentation publique de decaf comme piste de relecture](https://github.com/decaf-emu/decaf-emu/blob/master/src/libdecaf/src/cafe/libraries/coreinit/coreinit_ghs.cpp), sans copier ni exécuter son runtime. Elle modélise un verrou unique sans paramètre.

**Tests ajoutés/modifiés et ce qu’ils couvrent précisément :**
- Banc privé Linux x86‑64 : cible du premier trampoline, cadres de pile, registres sauvés, adresse de retour, transfert vers le relais du verrou. Le second prologue est testé indépendamment avec son pointeur propre. La connexion entre les points de contrôle de ces sondes est explicite, pas un démarrage complet.

**Limites connues / pas encore gérées :**
- Le verrou n’est pas implémenté. Le troisième constructeur n’a pas rendu la main, et le second trampoline n’a pas encore été appelé par la vraie boucle.

**Prochaine étape prévue :**
- Recouper le contrat de `__ghsLock` et `__ghsUnlock` et relever les voies de libération sur le chemin d’initialisation, avant d’en écrire un modèle borné et testé.

**Question ouverte pour une relecture externe (s’il y en a une) :**
- decaf modélise `__ghsLock` comme un verrou global sans paramètre. Le RPX place 2 dans r3 juste avant son relais : quelle source indépendante peut confirmer si cette valeur est ignorée ou fait partie du contrat, et quel test distinguerait les deux ?

## 2026-12-14 — Le troisième constructeur atteint une nouvelle dépendance

**Ce qui a été fait :**
- Fait entrer la vraie boucle dans le troisième constructeur. Il initialise et enregistre ses deux premiers objets comme attendu, puis s’arrête devant le premier appel inédit. Le quatrième constructeur, qui réutilise les dépendances connues, se termine sur un banc séparé.
- Inspecté les premiers appels des entrées suivantes : plusieurs réutilisent les mêmes fonctions, mais certaines ajoutent des dépendances. Ce n’est pas encore un groupe exécutable de bout en bout.

**Décisions techniques prises et pourquoi :**
- Faire avancer la boucle jusqu’aux nouvelles dépendances au lieu de sauter le troisième constructeur. Tester le quatrième à part sans faire passer son succès pour un résultat de la boucle.
- Conserver les données du jeu et les bancs qui en découlent dans l’atelier privé.

**Tests ajoutés/modifiés et ce qu’ils couvrent précisément :**
- Banc privé Linux x86‑64 : champs calculés, liens de la liste, index de la boucle et contexte au point d’arrêt dans le troisième constructeur. Pour le quatrième, champs, enregistrement et retour avec pile et registres restaurés. Pas de changement du traducteur public à ce jalon.

**Limites connues / pas encore gérées :**
- Les nouvelles dépendances du troisième constructeur bloquent la boucle. Le quatrième n’a pas encore été appelé par la boucle ; le cinquième a d’autres dépendances à vérifier.

**Prochaine étape prévue :**
- Suivre le premier nouveau trampoline jusque dans sa cible et identifier le premier appel requis. Ne réintégrer le quatrième dans la boucle qu’après validation du retour complet du troisième.

## 2026-12-14 — La boucle originale appelle ses deux premières routines

**Ce qui a été fait :**
- Recompilé la routine d’initialisation intégrale avec ses deux premiers constructeurs : sur le banc Linux x86‑64, c’est la boucle originale qui lit les entrées de la table et les appelle. Sur la vraie table, elle s’arrête au troisième appel non lié.

**Décisions techniques prises et pourquoi :**
- Autoriser les destinations de chaque site d’appel indirect explicitement, plutôt que d’accepter toute fonction connue. Une sonde interrompue n’est pas un démarrage réussi : reprendre depuis un état froid, pas depuis son drapeau d’initialisation déjà posé.
- Garder le RPX et le banc propre au jeu privés ; seules les sources génériques, les tests synthétiques et les notes sont versionnés.

**Tests ajoutés/modifiés et ce qu’ils couvrent précisément :**
- Test synthétique écrit avant l’implémentation et constaté en échec : le site appelle une cible déclarée et rejette une autre fonction pourtant traduite. La suite passe ensuite.
- Banc privé : table réelle, contrôle mémoire après deux appels et arrêt avant la troisième cible ; retour normal avec terminaison après les deux entrées (table raccourcie dans le banc), chemin déjà initialisé et épuisement du budget.

**Limites connues / pas encore gérées :**
- Le troisième constructeur, le reste de la table, la suite du démarrage, le menu et l’exécution Windows ne sont pas validés. Les listes par site sont encore explicites.

**Prochaine étape prévue :**
- Identifier puis traduire la prochaine routine de la table. L’ajouter à la liste seulement après vérification indépendante de ses effets.

## 2026-12-14 — Séparer appels et sauts locaux

**Ce qui a été fait :**
- Vérifié le retour de relecture : les labels internes étaient déjà exclus de la table d’appels, mais il n’existait pas de route distincte pour un saut indirect local. Ajouté cette route au traducteur.

**Décisions techniques prises et pourquoi :**
- Les appels gardent une table d’entrées appelables. Un saut indirect local utilise une liste de labels autorisés, propre à son site et à sa fonction. Une cible inattendue provoque un échec explicite.
- Un trampoline ne garantit ni retour ni absence de retour : un trampoline d’appel terminal préserve LR et peut laisser sa destination revenir à l’appelant original. Le résultat de la destination est propagé, pas ignoré.

**Tests ajoutés/modifiés et ce qu’ils couvrent précisément :**
- Test synthétique écrit avant l’implémentation et constaté en échec. Il vérifie qu’un appel ne peut pas viser un label interne, qu’un saut local accepte son label mais refuse une entrée externe, et qu’un trampoline préserve le mécanisme de retour ou propage l’échec sans laisser reprendre l’appelant.

**Limites connues / pas encore gérées :**
- Les cibles locales sont déclarées explicitement. Les tables de saut ne sont pas reconnues automatiquement et le traducteur ne prouve pas qu’une fonction est sans retour. Aucun contenu du jeu publié.

**Prochaine étape prévue :**
- Faire appeler les deux routines déjà validées par la boucle d’initialisation réelle et contrôler l’arrêt au troisième constructeur.

**Question ouverte pour une relecture externe (s’il y en a une) :**
- Quelle preuve minimale exiger de l’analyse d’un site avant de lui attribuer automatiquement un ensemble fermé de cibles locales ?

## 2026-12-14 — Deux premiers constructeurs validés

**Ce qui a été fait :**
- Exécuté nativement les deux premiers constructeurs, dans l’ordre relevé dans la table réelle, sur un même état mémoire. Les quatre écritures et les quatre inscriptions ont été contrôlées. Ajouté un relevé de couverture des tests publics.

**Décisions techniques prises et pourquoi :**
- Ajouter seulement les instructions effectivement rencontrées. Plutôt que simuler un succès pour les deux routines de secours, les faire échouer explicitement si la sonde les atteint.
- Versionner uniquement le code et les tests synthétiques du projet et la documentation. RPX, données, C généré et bancs dérivés restent privés.
- Pour chaque nouvelle brique : écrire le test, le faire échouer sur la version précédente, implémenter, puis rejouer les tests et relier les résultats aux preuves. Cette règle commence avec les prochaines extensions ; le nouveau test synthétique de ce jalon a été écrit après l’implémentation.

**Tests ajoutés/modifiés et ce qu’ils couvrent précisément :**
- `check_packed_probe.py` : masque circulaire et résultat CR0/SO, OR immédiat, chargement multiple et absence de modification si le bloc est tronqué, appel direct non fourni refusé ou explicitement bloqué dans une sonde.
- Banc privé Linux x86‑64 : comparaison des champs produits avec une formule indépendante, contrôle de la liste d’objets et de la restauration de la pile, LR et registres non volatils. Les chemins pointeur nul et argument hors borne s’arrêtent comme prévu.

**Limites connues / pas encore gérées :**
- La boucle originale d’initialisation n’a pas encore exécuté ces deux constructeurs elle-même. La mémoire paginée, les flottants PPC, les vrais services Cafe OS et l’exécution sous Windows restent à valider.

**Prochaine étape prévue :**
- Brancher les deux premières cibles dans la boucle traduite, vérifier l’avancement de la table et l’arrêt explicite au prochain constructeur non lié.

**Question ouverte pour une relecture externe (s’il y en a une) :**
- Le modèle actuel de transfert indirect distingue-t-il assez clairement une entrée de fonction, un trampoline et une cible interne de table de saut ? Quel invariant et quel test synthétique ajouter avant d’étendre ce modèle ?
