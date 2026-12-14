# A-01 · OSInitMutex sur Wii U

[Mission](https://github.com/bramsjapan/tekken-tag2-natif/blob/618ee9796259c56b7bfb333aeedd2e2e519a4980/COLLABORATION.md) · [Base du jalon 26](https://github.com/bramsjapan/tekken-tag2-natif/tree/0b9b96c7b065658564907b2a0f56c2bb6130113f) · Relecture documentaire uniquement.

**Conclusion pour le banc.** Sur 44 octets, sept mots ont une valeur finale concordante. La file est vide, mais son champ parent contient l’adresse du mutex. Les quatre autres mots divergent entre les implémentations. Une remise à zéro globale masquerait cette différence. Aucune des sources consultées ne démontre les écritures exactes de Nintendo sur console.

## Interface et disposition

[WUT, déclarations](https://github.com/devkitPro/wut/blob/e278713e089927d330f52955db1fa53507bbed72/include/coreinit/mutex.h#L66-L78) déclare `void OSInitMutex(OSMutex *mutex)` et `void OSInitMutexEx(OSMutex *mutex, const char *name)`. Aucun résultat de succès à fabriquer. [decaf](https://github.com/decaf-emu/decaf-emu/blob/e6c528a20a41c34e0f9eb91dd3da40f119db2dee/src/libdecaf/src/cafe/libraries/coreinit/coreinit_mutex.cpp#L18-L38) et [Cemu](https://github.com/cemu-project/Cemu/blob/fa7a265e0370d7d740917b1b5a23bae7978133c4/src/Cafe/OS/libs/coreinit/coreinit_Synchronization.cpp#L216-L229) appellent la variante Ex avec un second argument nul. Cemu le type comme donnée opaque. L’appel simple ignore donc tout éventuel nom fourni dans le registre suivant dans ces deux modèles.

**Taille et offsets corroborés.** `sizeof(OSMutex) = 0x2C`. La file occupe 0x10 octets à +0x0C et le maillon 8 octets à +0x24. Voir [WUT mutex et maillon](https://github.com/devkitPro/wut/blob/e278713e089927d330f52955db1fa53507bbed72/include/coreinit/mutex.h#L24-L63), [WUT file](https://github.com/devkitPro/wut/blob/e278713e089927d330f52955db1fa53507bbed72/include/coreinit/threadqueue.h#L29-L39), [decaf mutex](https://github.com/decaf-emu/decaf-emu/blob/e6c528a20a41c34e0f9eb91dd3da40f119db2dee/src/libdecaf/src/cafe/libraries/coreinit/coreinit_mutex.h#L20-L63), [decaf file](https://github.com/decaf-emu/decaf-emu/blob/e6c528a20a41c34e0f9eb91dd3da40f119db2dee/src/libdecaf/src/cafe/libraries/coreinit/coreinit_thread.h#L81-L91) et [Cemu](https://github.com/cemu-project/Cemu/blob/fa7a265e0370d7d740917b1b5a23bae7978133c4/src/Cafe/OS/libs/coreinit/coreinit_Thread.h#L184-L211). Les en-têtes WUT et decaf sont très proches. Leur accord ne constitue pas deux mesures matérielles.

**Alignement probable de 4 octets** d’après les mots et pointeurs de 32 bits de la structure WUT sans suralignement explicite. Aucun contrôle direct d’alignement dans ces déclarations. Le compactage de la représentation hôte decaf ne fixe pas l’exigence Wii U. Employer une adresse multiple de 4 pour le test. Vérifier `alignof(OSMutex)` avec la chaîne cible WUT avant d’imposer cette règle. Le comportement sur adresse désalignée reste inconnu.

## État après l’appel simple

Offsets depuis la base invitée M, largeurs en octets. « Intact » signifie qu’aucune affectation à ce mot n’apparaît sur le chemin consulté de cette implémentation. Les liens D et C sous le tableau identifient les écritures et leurs auxiliaires.

| Offset | Largeur | Champ | decaf | Cemu | Conclusion pour le test |
|---|---:|---|---|---|---|
| 0x00 | 4 | tag | 0x6D557458 | littéral mUtX | 6D 55 74 58 en big-endian selon WUT et decaf [D1, C1] |
| 0x04 | 4 | name / userData | nul | nul | 0 [D1, C1] |
| 0x08 | 4 | inconnu | intact | 0 | indéterminé [D1, C1] |
| 0x0C | 4 | queue.head | nul | nul | 0 [D2, C2] |
| 0x10 | 4 | queue.tail | nul | nul | 0 [D2, C2] |
| 0x14 | 4 | queue.parent / userData | M | M | M, et non M + 0x0C [D1–D2, C1–C2] |
| 0x18 | 4 | queue + 0x0C, inconnu | intact | 0 | indéterminé [D2, C2] |
| 0x1C | 4 | owner | nul | nul | 0 [D1, C1] |
| 0x20 | 4 | count, signé | 0 | 0 | 0 [D1, C1] |
| 0x24 | 4 | link.next | nul | intact | indéterminé [D1, D3, C1] |
| 0x28 | 4 | link.prev | nul | intact | indéterminé [D1, D3, C1] |

- decaf · [D1 initialisation](https://github.com/decaf-emu/decaf-emu/blob/e6c528a20a41c34e0f9eb91dd3da40f119db2dee/src/libdecaf/src/cafe/libraries/coreinit/coreinit_mutex.cpp#L12-L38) · [D2 file](https://github.com/decaf-emu/decaf-emu/blob/e6c528a20a41c34e0f9eb91dd3da40f119db2dee/src/libdecaf/src/cafe/libraries/coreinit/coreinit_thread.cpp#L643-L649) · [D3 maillon](https://github.com/decaf-emu/decaf-emu/blob/e6c528a20a41c34e0f9eb91dd3da40f119db2dee/src/libdecaf/src/cafe/libraries/coreinit/coreinit_internal_queue.h#L26-L31).
- Cemu · [C1 initialisation et remarque sur les liens](https://github.com/cemu-project/Cemu/blob/fa7a265e0370d7d740917b1b5a23bae7978133c4/src/Cafe/OS/libs/coreinit/coreinit_Synchronization.cpp#L216-L246) · [C2 file](https://github.com/cemu-project/Cemu/blob/fa7a265e0370d7d740917b1b5a23bae7978133c4/src/Cafe/OS/libs/coreinit/coreinit_Thread.cpp#L1480-L1486). Le littéral multicaractère de Cemu confirme l’intention du tag, sans prouver seul l’ordre des octets en mémoire.

## File d’attente

L’initialisation ne met aucun thread en attente et ne réveille personne. Elle associe la file vide au mutex. Le maillon final sert à la liste des mutex détenus par le propriétaire, distincte de la file des threads en attente. L’initialisation d’un mutex déjà actif n’est pas couverte.

En contention, [decaf](https://github.com/decaf-emu/decaf-emu/blob/e6c528a20a41c34e0f9eb91dd3da40f119db2dee/src/libdecaf/src/cafe/libraries/coreinit/coreinit_mutex.cpp#L42-L70) et [Cemu](https://github.com/cemu-project/Cemu/blob/fa7a265e0370d7d740917b1b5a23bae7978133c4/src/Cafe/OS/libs/coreinit/coreinit_Synchronization.cpp#L231-L260) distinguent récursion du propriétaire et attente d’un autre thread. À la dernière libération, [decaf](https://github.com/decaf-emu/decaf-emu/blob/e6c528a20a41c34e0f9eb91dd3da40f119db2dee/src/libdecaf/src/cafe/libraries/coreinit/coreinit_mutex.cpp#L157-L184) fait [parcourir la file entière](https://github.com/decaf-emu/decaf-emu/blob/e6c528a20a41c34e0f9eb91dd3da40f119db2dee/src/libdecaf/src/cafe/libraries/coreinit/coreinit_scheduler.cpp#L500-L508) tandis que [Cemu](https://github.com/cemu-project/Cemu/blob/fa7a265e0370d7d740917b1b5a23bae7978133c4/src/Cafe/OS/libs/coreinit/coreinit_Synchronization.cpp#L313-L321) appelle un réveil individuel avec option spéciale. Ne déduire ni ordre FIFO, ni nombre garanti de réveils sur console. Aucun ordonnancement nécessaire au test d’initialisation.

## Test synthétique proposé, non exécuté

1. Placer un objet neuf à M = `0x10203044`, aligné à 4 mais pas à 8. Remplir ses 44 octets de `A5`, les 16 octets avant de `C3` et les 16 après de `3C`. Appeler la variante simple une fois.
2. Lire les sept mots déterminés en big-endian. Vérifier notamment `10 20 30 44` à +0x14, les deux extrémités nulles et les deux sentinelles intactes. Relever séparément les quatre mots divergents sans imposer zéro ni conservation. Un faux modèle qui efface tout doit échouer sur le parent même s’il rétablit le tag.
3. Pour le contrôle de bornes du banc, terminer la zone accessible exactement à M + 0x2C (borne exclue), puis la raccourcir d’un octet. Si le banc exige un objet complet, exiger un refus avant écriture dans le second cas. C’est une règle de sûreté proposée pour le banc, pas un comportement attribué à Cafe OS.

Pour lever les divergences, comparer deux objets neufs préremplis respectivement de `A5` et `5A` sur Wii U avec le véritable import. Comparer les images avant/après et relever la version système. Cela mesure les valeurs finales, sans prouver l’ordre des écritures ni exclure une réécriture de la même valeur.
