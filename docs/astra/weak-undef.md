# Symbole faible anonyme non défini et appel conditionnel

Base du projet [9e41fd9](https://github.com/bramsjapan/tekken-tag2-natif/commit/9e41fd9075523c3308366fc3a97386f3bd72e711). Lecture statique de deux chargeurs publics. Aucun RPX, aucune exécution du jeu ou des chargeurs. Ces modèles ne prouvent pas le comportement du chargeur Nintendo.

**Décision proposée pour le banc.** Calculer les demi-mots seulement à partir de valeurs établies. Conserver le site d'appel non résolu. Si le contrôle atteint un appel sans cible autorisée, signaler la tentative à son PC et suspendre avant transfert. Ne créer ni import, ni fonction fictive, ni retour réussi.

## Ce que les chargeurs font du symbole

On considère une entrée distincte de l'entrée ELF réservée d'indice zéro, avec `st_name = 0`, `STB_WEAK`, `STT_NOTYPE` et `SHN_UNDEF`. Un nom absent ne renseigne ni l'indice de l'entrée ni sa valeur. Soient S la valeur utilisée pour la relocalisation, A l'addend de **chaque** entrée RELA et P l'adresse chargée de l'instruction de branchement.

- [decaf, commit e6c528a20](https://github.com/decaf-emu/decaf-emu/commit/e6c528a20a41c34e0f9eb91dd3da40f119db2dee) — [résolution](https://github.com/decaf-emu/decaf-emu/blob/e6c528a20a41c34e0f9eb91dd3da40f119db2dee/src/libdecaf/src/cafe/loader/cafe_loader_reloc.cpp#L74-L90) et [lecture de la valeur et de la liaison](https://github.com/decaf-emu/decaf-emu/blob/e6c528a20a41c34e0f9eb91dd3da40f119db2dee/src/libdecaf/src/cafe/loader/cafe_loader_reloc.cpp#L569-L628). L'indice de section 0 fait sauter le réadressage avant la recherche d'import. La passe RELA reprend la valeur du symbole. Le traitement séparé du marqueur interne `0xCDxxxxxx` ramène ce marqueur à zéro pour un faible. La section indéfinie ne pose pas elle-même ce marqueur.
- [Cemu, commit fa7a265e0](https://github.com/cemu-project/Cemu/commit/fa7a265e0370d7d740917b1b5a23bae7978133c4) — [résolution](https://github.com/cemu-project/Cemu/blob/fa7a265e0370d7d740917b1b5a23bae7978133c4/src/Cafe/OS/RPL/rpl.cpp#L919-L931) et [passage à la relocalisation](https://github.com/cemu-project/Cemu/blob/fa7a265e0370d7d740917b1b5a23bae7978133c4/src/Cafe/OS/RPL/rpl.cpp#L1313-L1356). Même saut pour la section 0. La passe RELA lit la valeur existante et transmet la liaison 2. Le marqueur interne suit une voie d'erreur distincte. Aucune recherche par nom à déduire ici.

Il faut donc contrôler `st_value` et les addends. Le triplet de métadonnées seul ne suffit pas à poser S = 0. `STT_NOTYPE` n'établit aucune signature de fonction.

## Construction de l'adresse et branchement

Pour V = (S + A) modulo 2³², les deux chargeurs écrivent `LO = V & 0xffff` et `HA = ((V + 0x8000) >> 16) & 0xffff`. Voir [decaf](https://github.com/decaf-emu/decaf-emu/blob/e6c528a20a41c34e0f9eb91dd3da40f119db2dee/src/libdecaf/src/cafe/loader/cafe_loader_reloc.cpp#L158-L161), [ses demi-mots](https://github.com/decaf-emu/decaf-emu/blob/e6c528a20a41c34e0f9eb91dd3da40f119db2dee/src/libdecaf/src/cafe/loader/cafe_loader_reloc.cpp#L202-L210) et [Cemu](https://github.com/cemu-project/Cemu/blob/fa7a265e0370d7d740917b1b5a23bae7978133c4/src/Cafe/OS/RPL/rpl.cpp#L1069-L1081). Avec la même expression aux deux sites, une paire de type `lis` puis `addi` reconstitue V grâce à l'extension signée du bas. Vérifier les instructions consommatrices et le registre effectivement comparé. Avec S = A = 0, l'adresse reconstruite vaut zéro.

Pour un `bl` relatif initial (AA = 0, LK = 1), les deux chemins **divergent** :

| Chargeur | Traitement de REL24 | Cas S = 0, A = 0 |
| --- | --- | --- |
| [decaf](https://github.com/decaf-emu/decaf-emu/blob/e6c528a20a41c34e0f9eb91dd3da40f119db2dee/src/libdecaf/src/cafe/loader/cafe_loader_reloc.cpp#L261-L270) et [encodage](https://github.com/decaf-emu/decaf-emu/blob/e6c528a20a41c34e0f9eb91dd3da40f119db2dee/src/libdecaf/src/cafe/loader/cafe_loader_reloc.cpp#L332-L359) | Si le symbole est faible et S nul, substitution locale de P à S avant l'addition de A. La distance directe devient A. | Déplacement 0, donc branchement sur P lui-même si exécuté. Aucun effet rétroactif sur HA ou LO. |
| [Cemu](https://github.com/cemu-project/Cemu/blob/fa7a265e0370d7d740917b1b5a23bae7978133c4/src/Cafe/OS/RPL/rpl.cpp#L1088-L1113) et [trampoline](https://github.com/cemu-project/Cemu/blob/fa7a265e0370d7d740917b1b5a23bae7978133c4/src/Cafe/OS/RPL/rpl.cpp#L138-L158) | Aucun cas faible dans cette branche. Distance S + A − P. Hors portée, branchement absolu vers un trampoline qui vise S + A. | Destination finale zéro, directement si accessible ou via le trampoline. |

`REL24` décrit aussi des branches sans lien. Vérifier l'opcode et LK, le chemin pris, puis l'autorisation de la cible. Une adresse nulle ne désactive pas un `bl` atteint. Ni une auto-branche ni un trampoline vers zéro ne prouvent l'existence d'une fonction appelable.

## Un seul test proposé, deux passages sur le même fragment synthétique

Fixer S et les trois addends à zéro. Reconstruire l'adresse par HA/LO, la comparer à zéro, puis utiliser une branche conditionnelle vers le site `bl` à P si la valeur est non nulle. Le chemin séquentiel écrit un témoin et saute après le site. Placer une sonde au décodage dynamique du `bl`, après sélection du chemin et avant tout transfert. Compter séparément les tentatives et les entrées dans une cible. Aucun appel n'est autorisé.

1. **Passage normal.** La comparaison donne égalité. La branche vers P n'est pas prise. Témoin écrit, zéro tentative, zéro entrée.
2. **Témoin négatif.** Repartir du même état et inverser uniquement le résultat de la condition dans le banc après la comparaison. Garder les mêmes relocalisations et la même adresse nulle. Exiger une tentative unique à P, refus avant transfert, témoin intact et zéro entrée. Ne jamais suivre l'auto-branche ni exécuter à zéro.

Le second passage vérifie la détection d'un appel tenté. Il ne prédit pas le chemin réel. Une erreur à la préparation du fragment ou le seul relevé statique de REL24 ne valident aucun des deux passages.
