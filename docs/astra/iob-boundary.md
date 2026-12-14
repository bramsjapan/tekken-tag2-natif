# Après le premier drapeau en mode 0 — adresse opaque de `_iob`

Base `c9f1e58`, B‑09 intégrée. Point de reprise communiqué par Dot : le helper a reçu une adresse et le banc est arrivé à la première écriture du drapeau. Aucun accès au contenu de `_iob` n'est établi ici. Aucun octet du jeu ou de la bibliothèque système ne sert de référence aux tests.

## Ce que les émulateurs permettent de comparer

- [Cemu, représentation](https://github.com/cemu-project/Cemu/blob/fa7a265e0370d7d740917b1b5a23bae7978133c4/src/Cafe/OS/libs/coreinit/coreinit_GHS.cpp#L9-L22) et [initialisation et export](https://github.com/cemu-project/Cemu/blob/fa7a265e0370d7d740917b1b5a23bae7978133c4/src/Cafe/OS/libs/coreinit/coreinit_GHS.cpp#L44-L70). Cemu exporte l'adresse du tableau. Chaque entrée contient quatre mots de 32 bits gros-boutistes, dont le dernier porte les drapeaux. Les trois premiers restent peu documentés. Le modèle prévoit 100 entrées. L'affectation de sortie à l'indice 1 apparaît deux fois avant l'ajout des canaux.
- [decaf, types et offsets](https://github.com/decaf-emu/decaf-emu/blob/e6c528a20a41c34e0f9eb91dd3da40f119db2dee/src/libdecaf/src/cafe/libraries/coreinit/coreinit_ghs.cpp#L27-L56), [initialisation](https://github.com/decaf-emu/decaf-emu/blob/e6c528a20a41c34e0f9eb91dd3da40f119db2dee/src/libdecaf/src/cafe/libraries/coreinit/coreinit_ghs.cpp#L317-L348) et [exports de données](https://github.com/decaf-emu/decaf-emu/blob/e6c528a20a41c34e0f9eb91dd3da40f119db2dee/src/libdecaf/src/cafe/libraries/coreinit/coreinit_ghs.cpp#L544-L546). decaf modélise 20 entrées, deux pointeurs, un compteur signé et un mot d'information. Il distingue le tableau de ses verrous et active l'écriture aux indices 1 et 2.

La taille de 16 octets par entrée et la position +12 du dernier mot concordent dans ces modèles. Les limites et les drapeaux initiaux divergent, notamment pour l'entrée standard (masque 1 chez Cemu, champ au bit 2 chez decaf). Aucun des deux ne prouve l'ABI Nintendo, l'état initial, l'indice utilisé ni le premier accès du helper. Ne déduire aucune étendue à mapper de ces chiffres.

## Contrôle synthétique

`python3 -B -m unittest discover -s tests -p 'check_iob_boundary.py' -v`

Le test fabrique des préfixes arbitraires. Seule une petite zone locale est présente. Deux adresses opaques distinctes restent hors carte. Le préfixe écrit une adresse et un mot local puis relit le premier emplacement. Ces trois accès sont locaux. Les variantes tentent ensuite une lecture par mot, une lecture par octet ou une écriture via l'adresse relue. Le refus précède toute écriture suivante. Un quatrième témoin sort de la zone locale avec le même statut de refus mais une adresse fixe.

`tests/probe_memory_trace.h` s'inclut immédiatement avant le C généré dans une unité de test. Retirer les macros `ppc_word` et `ppc_byte` juste après avec `#undef`. Appeler `probe_trace_reset()` avant chaque essai. Examiner `probe_trace.requests[0..count)` et écarter toute conclusion si `overflow` est levé. Trace sérielle limitée à 64 demandes par unité de traduction. Les contrôles d'origine rendent leurs pointeurs inchangés. Le journal enregistre des demandes d'accès, y compris les refus. Une vérification accordée peut précéder une opération multi-mot finalement annulée. Les accès directs de l'hôte et les hooks hors instrumentation échappent à ce relevé.

## Reprise privée par Dot

1. Repartir du même instant après le premier drapeau, mode 0. Conserver les régions locales autorisées et vérifier séparément que l'adresse importée et ses dérivés étudiés restent hors carte. Ne pas fournir de contenu factice.
2. Sur deux exécutions contrôlées, changer uniquement l'adresse de liaison de l'import en actualisant ses copies dérivées. Comparer les chemins et les demandes dans l'ordre. Une écriture locale peut transporter la valeur importée. C'est l'adresse effective de destination qui classe l'écriture.
3. Isoler l'instruction candidate par deux préfixes bornés, avant puis avec cette instruction. Confirmer le PC par le découpage et la provenance des registres. Le journal seul ne contient aucun PC. Si la demande suit le déplacement de l'import à décalage constant, vérifier aussi la chaîne de calcul et les alias. Un refus fixe, une divergence de chemin, un hook opaque ou une adresse hors carte sans provenance laissent l'attribution ouverte.
4. S'arrêter au premier accès dépendant confirmé. Consigner en privé PC, sens, largeur, décalage, permissions et statut. Distinguer une tentative refusée d'une lecture ou écriture achevée. Pour aller plus loin il faudra une preuve séparée sur la région et, en lecture, les données requises. Aucun remplissage automatique ni nouvelle permission.
