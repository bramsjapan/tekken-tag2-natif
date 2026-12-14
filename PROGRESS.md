# Tekken Tag Tournament 2 Wii U Edition — portage Windows natif

## 14 décembre 2026 · Jalon 0 — Faisabilité et preuve de traduction

**Verdict : faisable en principe ; compatibilité avec notre dump non démontrée.** Un compilateur PowerPC ne suffit pas : son résultat doit également retrouver les services de la Wii U. Le livrable final visé est un PE x86-64 qui exécute du code traduit avant compilation, sans interpréteur, JIT ni processus Cemu. Une couche de compatibilité écrite pour les API Cafe reste nécessaire ; elle n’implique pas l’émulation du processeur.

### Mesuré sur le fichier original (lecture seule)

- WUA de 15 418 327 795 octets (14,36 Gio). Signature de pied ZArchive, version de format et longueur cohérentes. Index : 410 entrées. Le hachage intégral et tous les fichiers de l’archive n’ont pas été contrôlés.
- Arborescence unique : `0000000000000000_v0/{code,content,meta}`. L’intitulé du répertoire est générique et **ne donne pas la version du jeu**. Pas de dossier de mise à jour distinct ; `app.xml` indique `0010` en hexadécimal et `meta.xml` indique 16 en décimal. Les métadonnées déclarent donc v16 ; elles ne certifient pas que chaque ressource correspond à une référence officielle.
- `meta.xml` : région `00000004` (Europe), produit `WUP-P-AKNP`, identifiant de titre `000500001010F800`. Le suffixe « Rev 1 » est dans le nom du fichier, pas dans la mesure de version interne.
- `cos.xml` désigne `Tekken.rpx`. Ce dernier mesure 62 966 080 octets ; SHA-256 `fc0270465d384386f67804e48716e30bfbe85a5a1004e3a6bfe3ac75f9de5019`.
- ELF32 big-endian Wii U, type 0xFE01, machine PowerPC (20), entrée 0x08966B7C. 34 sections ; `.text` (décompressée) : 119 076 912 octets. 1 803 220 entrées de relocation et 1 210 037 entrées dans la table des symboles ; **ce ne sont pas des nombres de fonctions**. Aucun code du jeu exécuté.
- 19 sections d’import identifiées, couvrant 16 modules distincts : `coreinit`, `proc_ui`, `nlibcurl`, `nsysnet`, `gx2`, `snd_core`, `dmae`, `nn_save`, `nn_act`, `vpad`, `nn_fp`, `nn_ac`, `nn_acp`, `padscore`, `nn_ndm`, `snd_user`. C’est un inventaire **statique par module**, pas un inventaire des appels dynamiques, fonctions ou objets importés.

### Outils : revue de sélection, aucun portage tiers exécuté

| Source | Décision |
|---|---|
| [Exzap/ZArchive](https://github.com/Exzap/ZArchive) | Structures et lecteur examinés pour vérifier les offsets, le pied et les blocs. Notre sonde en lecture seule utilise Node/zlib déjà présent, aucun exécutable de ce dépôt installé. |
| [nWiiURecomp](https://github.com/BlackLineInteractive/nWiiURecomp) | Candidat Wii U le plus direct à auditer : analyse RPX/RPL, PowerPC → C++ et couche Cafe. GPL-3.0 déclarée. Leur propre jalon indique un démarrage coopératif Zelda, pas une validation Tekken. Pour un exécutable sans Cemu, évaluer uniquement la traduction et la couche autonome, pas l’hôte dérivé de Cemu. |
| [ZeldaWWHDRecomp](https://github.com/ZeldaWWHDRecomp/ZeldaWWHDRecomp) | Référence d’architecture Wii U, MPL-2.0 pour le projet principal : C généré, API Cafe implémentées et rendu Vulkan/Metal. Codes, profils et adresses spécifiques à Zelda ne sont pas des profils Tekken. Pas de binaire ni de code importé. |
| [XenonRecomp](https://github.com/hedge-dev/XenonRecomp) | Outil PowerPC intéressant pour la méthode, mais vise le format XEX et l’ABI Xbox 360. Pas de voie directe vers RPX/Cafe. |
| [wut](https://github.com/devkitPro/wut) | À auditer comme référence de signatures/structures Cafe, pas comme recompilateur hôte. |

Avant exécution d’un outil tiers : choisir un commit et vérifier sa licence et celle de ses dépendances, examiner les scripts, CMake, téléchargements et sous-modules à ce commit ; compiler en espace isolé sans secrets ni jeu, en coupant l’accès réseau pendant la compilation si possible, puis tester d’abord sur un cas synthétique. Le présent filtrage documentaire n’est pas cet audit intégral. Golden Fist Launcher et portages précompilés exclus.

### Prototype indépendant : ce qui passe

- La chaîne synthétique traduit `lwz/addi/add/blr` vers du C, puis le compile. Le code est généré **avant** exécution ; pas de décodeur d’instructions dans le binaire.
- Sur Linux x86-64 : calcul attendu vérifié, y compris lecture big-endian et immédiat négatif ; quatre accès mémoire non pris en charge sont rejetés ; opcode inconnu rejeté avant compilation.
- La même source a produit un fichier PE32+ x86-64 avec ABI Microsoft sur le cloud. Inspection statique réussie ; **pas d’exécution sur Windows**. Ce fichier ne contient et ne lance pas Tekken.
- L’archive du jeu, le RPX et les ressources n’ont pas été copiés vers le cloud. Espace libre mesuré sur le cloud : 9,3 Gio. Garder les données sur le PC ; le dépôt source, s’il est créé, n’inclut que notre code, nos tests et les notes/empreintes.

### Prochains jalons, dans l’ordre

1. **Cartographie RPX** : classer les relocations par type, distinguer fonctions/objets/imports et résoudre un sous-ensemble de symboles ; valider en lecture seule sur le SHA-256 connu. Vérifier les sauts calculés et tables de sélection ; ne pas supposer que chaque entrée symbole est une fonction.
2. **Première fonction réelle vérifiable** : isoler une petite routine déterministe sans dépendance système. Ajouter branchements, registres CR/LR/CTR et adressage à la demande ; comparer registres et mémoire avec une spécification ou une référence indépendante sur des vecteurs connus. Refuser toute instruction non prise en charge.
3. **Démarrage sans rendu** : appliquer relocations, établir ABI Cafe (pile, mémoire big-endian, zones de données, TLS et callbacks). Implémenter les services de journal, temps, fichiers et threads. Journaliser et arrêter explicitement sur un import inconnu ; ne pas masquer les retours système.
4. **Programme Windows progressif** : tester notre PE sur Windows isolé, puis premier rendu via une couche GX2 → Vulkan (surfaces, textures, shaders, synchronisation) ; audio `snd_core/snd_user` via un backend hôte et commandes `vpad/padscore` via manettes Windows. Progression : premier rendu, menu, son et manette, combat local, sauvegarde. Services réseau à traiter séparément, sans contact avec les services d’origine durant les premiers tests.
5. **Stockage** : petites extractions ciblées/résumés, compilation par modules. Les ressources et bibliothèques d’origine doivent rester locales ; aucun push de WUA/RPX ou de ressources. Les tests GPU et de jeu complet nécessiteront un environnement Windows adapté.

### Reproduire sans le jeu

Sur Linux : `sh verify.sh`. Pour compiler et inspecter aussi le PE de test avec GCC et GNU ld prenant en charge `i386pep` : `sh verify.sh --windows`. La sonde séparée : `node inspect-wua.cjs "chemin/jeu.wua"` (Node 24 dans la vérification). La sonde est limitée au format et à la structure de ce dump, ne s’exécute pas sur le jeu et n’écrit aucun fichier.

## 14 décembre 2026 · Jalon 1 — Cartographie et première routine

- Sur le RPX Europe v16 dont l’empreinte est ci-dessus, la sonde a vérifié la structure et les indices de symboles des 1 803 220 entrées RELA. Les adresses de destination sont toutes dans les plages virtuelles décompressées des sections cibles.
- Répartition : `.text` 1 595 484 (1 095 913 types 4/ADDR16_LO ; 450 584 types 6/ADDR16_HA ; 48 987 types 10/REL24), `.rodata` 192 244 et `.data` 15 492 (type 1/ADDR32). [Noms des types PowerPC dans LLVM](https://github.com/llvm/llvm-project/blob/main/llvm/include/llvm/BinaryFormat/ELFRelocs/PowerPC.def). Ces relocations sont recensées, pas encore appliquées.
- Le filtrage a retenu 11 799 adresses candidates (petits symboles fonction sans relocation dans leur corps, avec seulement les instructions entières sélectionnées). Ce nombre ne dit pas combien de fonctions complètes sont déjà traduisibles ni couvertes par les tests.
- Première routine réelle repérée à l’adresse virtuelle `0x089F4D8C` : deux instructions, sans appel externe ni relocation. La sonde a vérifié la séquence sur le PC en lecture seule. Sur le cloud, les deux instructions standard ont été réencodées à partir des opérandes relevés, passées au mini-traducteur, compilées en x86-64 et exécutées sur 4 104 entrées, dont les cas de débordement à 32 bits ; le résultat suit la règle `(entrée + 4) modulo 2³²` et les autres registres modélisés restent inchangés. Cette vérification compare à la sémantique attendue, pas à une exécution du jeu original.
- `sh verify-leaf.sh` reproduit le test x86-64 Linux avec un petit exemple standard ; le WUA, le RPX et les binaires générés ne sont pas dans le dépôt. Aucun démarrage du jeu ni exécution Windows de cette routine à ce stade.
- **Suite :** appliquer d’abord les relocations de données et de branchements à des cas tests, puis traduire une fonction avec plusieurs chemins et un appel. L’objectif reste un `.exe` Windows natif ; l’exécution Linux est une preuve intermédiaire uniquement.

## 14 décembre 2026 · Jalon 2 — Relocations et appels directs

1. **Relocations.** Les quatre types observés dans ce RPX sont implémentés pour des adresses de symboles déjà résolues : ADDR32, ADDR16_LO, ADDR16_HA et REL24. Les tests vérifient l’ordre big-endian, la retenue de la partie haute, les branches avant/arrière et leurs limites, ainsi que le rejet des adresses invalides et écritures chevauchantes. Le code modifie une copie, pas l’entrée.
2. **Appels entre fonctions.** Une séquence PowerPC synthétique de deux fonctions est reliée avec REL24, traduite en appels C directs (sans interpréteur), compilée et exécutée sous Linux x86-64. Les **4 099 cas** vérifient le résultat, la restauration de l’adresse de retour (registre LR) et la conservation des autres registres. Les cibles non identifiées, appels récursifs et instructions inconnues sont rejetés.
3. **Windows.** Le même banc a été compilé en PE32+ x86-64 ; architecture et format contrôlés dans l’en-tête, pas d’exécution Windows pour l’instant.

Reproduire : `python3 -B tests/check_link.py -v` ; ajouter `CHECK_WINDOWS=1` pour la compilation Windows et le contrôle de l’en-tête. Les cinq groupes de tests passent. Les anciens bancs continuent de passer.

**Limites :** la résolution des symboles/imports du vrai RPX n’est pas branchée sur ce nouveau code et aucune de ses relocations n’a été appliquée au jeu pour le moment. Ni pile ABI générale, ni branchements conditionnels, ni démarrage du jeu. Prochain ordre : classifier les symboles locaux/imports de l’ELF Wii U, valider une relocalisation locale sur une copie en mémoire, puis traduire un appel réel connu.

## 14 décembre 2026 · Jalon 3 — Lecture RPX et édition de liens partielle hors ligne

- `rpx_image.py` lit un RPX local sans l’exécuter : ELF32 big-endian, sections éventuellement compressées, index RELA et table de symboles liée. Il distingue les symboles locaux, absolus, importés, non définis, non pris en charge ou hors plage. L’option `--apply-local` applique uniquement les adresses résolues dans des copies en mémoire aux adresses virtuelles d’origine ; elle ne fabrique pas un RPX modifié sur disque. Un import ou symbole indéfini conserve ses octets et reste signalé comme non résolu. Le résultat ne constitue pas un module prêt à démarrer.
- **Tests cloud :** cinq groupes réussis sur un RPX construit par le test, dont lecture des sections compressées, traitement de quatre types de relocation, refus des entrées invalides et contrôle des octets d’entrée avant/après. Le test de bout en bout lit une image RPX synthétique, résout l’appel interne, génère du C statique, puis exécute son résultat Linux x86-64 sur **4 099 cas**. Aucun interpréteur d’instructions dans le binaire généré.
- **Portée :** le fichier Tekken n’est pas présent sur le cloud. Ce lecteur et ce test de bout en bout n’ont donc pas été exécutés contre le vrai RPX ; aucun nouvel accès au PC pendant ce jalon. Les références du format ont été lues, pas copiées ni exécutées ([chargeur RPX de Cemu](https://github.com/cemu-project/Cemu/blob/main/src/Cafe/OS/RPL/rpl.cpp)).
- Reproduire sur des données de test : `python3 -B tests/check_rpx.py -v`. Si un RPX est disponible dans l’environnement approprié et que son accès est autorisé : `python3 -B rpx_image.py fichier.rpx` pour l’inventaire, puis `--apply-local` pour le contrôle en mémoire. Les prochaines briques indépendantes sont les branches conditionnelles et la cartographie des services Cafe ; un premier appel du vrai Tekken reste non validé.

## 14 décembre 2026 · Jalon 4 — Choix conditionnels traduits en code natif

- Le générateur statique traduit maintenant les comparaisons immédiates entières 32 bits signées et non signées, ainsi que les branches directes vers l’avant dans une même fonction. Il représente les champs du registre de conditions (CR), préserve les champs non concernés et répercute le bit SO du registre XER. Il produit des labels et sauts C à la compilation, pas un décodeur en cours d’exécution. [Référence IBM : instructions PowerPC](https://www.ibm.com/docs/ssw_aix_71/assembler/assembler_pdf.pdf).
- **Vérifié en Linux x86-64** sur 4 112 cas avec une fonction synthétique : bords signés, égalité non signée, chemins pris/non pris, bit SO et conservation du reste du contexte. Six formes non prises en charge (dont branche arrière, cible hors fonction et variante CTR) sont rejetées. Les bancs précédents passent toujours.
- Reproduire : `python3 -B tests/check_branches.py -v`. Pas d’exécution sur le PC de Bryanfury ni d’essai sur le vrai RPX. Les boucles, branches indirectes et appels du système de la Wii U ne sont pas encore traduits.

## 14 décembre 2026 · Jalon 5 — Pile invitée et mémoire de travail

- Traduction statique de `lwz`, `lwzu`, `stw` et `stwu` sur une plage mémoire invitée bornée. Chargement/stockage big-endian ; accès non alignés, hors plage ou formes de mise à jour invalides rejetés. Une instruction d’accès rejetée ne met pas à jour ses registres. Pour `stwu r1,d(r1)`, la valeur stockée est l’ancien pointeur de pile, avant la mise à jour. [Référence IBM : stwu](https://www.ibm.com/docs/en/aix/7.2.0?topic=set-stwu-stu-store-word-update-instruction) et [lwzu](https://www.ibm.com/docs/en/aix/7.1.0?topic=set-lwzu-lu-load-word-zero-update-instruction).
- **2 050 entrées vérifiées en x86-64 Linux** avec deux fonctions de test. L’appelant et l’appelé construisent leurs propres cadres de pile ; l’adresse de retour est stockée en mémoire, rechargée et restaurée. L’ordre des octets, les chaînages de pile et les zones voisines non touchées sont contrôlés. Les cas limites d’accès et les bancs antérieurs passent aussi. Le banc d’appels antérieur compile toujours en PE x86-64 ; le nouveau test mémoire n’a pas été exécuté sous Windows.
- Reproduire : `python3 -B tests/check_stack.py -v`. Pas d’accès au PC pour ce jalon, et le vrai jeu n’a pas été lancé. C’est une première convention de pile, pas encore l’ABI complète de Cafe : pas de mémoire multi-segments, de flottants, d’exceptions ni de gestion générale des boucles/imports. Prochaines briques indépendantes : contrôle des boucles et carte de mémoire segmentée.

## 14 décembre 2026 · Jalon 6 — Boucles et carte mémoire

- Les boucles locales sont compilées avec des sauts C directs. `mtctr`, `mfctr`, `bdnz`, `bdz` et les retours arrière locaux des formes déjà prises en charge utilisent un quota explicite : un retour arrière pris consomme une unité ; épuisement signalé au code appelant. La sémantique du compteur est testée y compris lorsque le décrément de zéro reboucle sur 32 bits. [Référence IBM : branche conditionnelle](https://www.ibm.com/docs/en/aix/7.1.0?topic=set-bc-branch-conditional-instruction).
- Carte mémoire invitée dans le banc : code et constantes en lecture seule, pile en lecture/écriture. Rejet des zones chevauchantes ou qui dépassent l’espace d’adressage, des trous entre zones, des accès qui franchissent la limite et des écritures sans droit. Il s’agit d’autorisations de lecture/écriture des données ; pas d’implémentation générale des autorisations d’exécution.
- **1 024 vecteurs de boucle** passent en x86-64 Linux, plus les tests de limite, de compteur à zéro et de permissions. Les bancs antérieurs passent et le PE Windows de test est toujours produit et inspecté, pas exécuté.
- Reproduire : `python3 -B tests/check_loops_map.py -v`. Tableau des étapes dans [ROADMAP.md](ROADMAP.md). Pas d’accès au PC pendant ce jalon. Les cibles calculées à l’exécution et la couche de services Cafe restent à implémenter.

## 14 décembre 2026 · Jalon 7 — Appels indirects vers des fonctions traduites

- `bctrl` choisit une fonction connue à partir de CTR et écrit l’adresse de retour dans LR. Un `bctr` final peut aussi transférer l’exécution à une entrée connue en préservant LR. Le générateur produit les cibles possibles à l’avance et le programme choisit entre des appels C natifs ; une adresse invitée n’est jamais convertie en pointeur de fonction hôte. Les deux bits de poids faible de CTR sont ignorés, conformément à [la référence d’architecture PowerPC 405](https://bitsavers.trailing-edge.com/components/ibm/powerpc/PPC405/GK10-3118-03_PowerPC_405GP_Embedded_Processor_Users_Manual_Volume_2_Jun2000.pdf#page=80).
- **2 048 vecteurs natifs x86-64** ont testé une table d’adresses de fonctions en mémoire, avec contrôle du résultat et des adresses de retour. Cas séparés : cible inconnue, saut au milieu d’une fonction et cycle indirect rejetés ; saut final autorisé vers une vraie entrée. La profondeur d’appels indirects du prototype est plafonnée. Les 21 tests de régression Python et les deux bancs shell passent sur le cloud.
- Reproduire : `python3 -B tests/check_indirect.py -v`. Pas d’accès au PC pendant ce jalon. Les tables de rebonds calculés au milieu d’une fonction et les appels vers les API de la Wii U ne sont pas inclus. Avant d’ajouter des instructions au hasard, examiner les points réellement rencontrés par les premières fonctions du jeu et comparer la couverture avec un outil Wii U existant audité.

## 14 décembre 2026 · Jalon 8 — Vérification d’un analyseur Wii U indépendant

- [Audit détaillé des outils](AUDIT-OUTILS.md). nWiiURecomp est utile comme **analyseur de référence**, pas retenu tel quel pour produire le portage : son runtime prévoit l’interprétation en secours et son fichier LICENSE épinglé est défectueux.
- Compilé uniquement l’analyseur sur le cloud. Cinq tests amont réussis et comparaison indépendante de notre fixture : **11 sections, 8 relocations, 1 module d’import et le même appel interne**. Notre propre validation de l’ABI Cafe, du point d’entrée et de FILEINFO a été renforcée ; 22 tests passent.
- Le recompilateur tiers, le runtime, l’interface et les scripts d’installation/packaging n’ont pas été exécutés. Aucun code tiers ni contenu du jeu ajouté au dépôt. L’étape suivante vise directement la couverture d’un vrai bloc, pas l’ajout d’instructions au hasard.

## 14 décembre 2026 · Jalon 9 — L’analyseur alimente le traducteur automatiquement

- `compile_group.py` accepte un RPX et son manifeste local, vérifie l’empreinte SHA‑256, sélectionne l’entrée et ses fonctions appelées, puis applique seulement les relocations de ce groupe et vérifie que les appels trouvés dans les instructions correspondent au manifeste. Il émet du C vers stdout, sans toucher à l’entrée. Un appel manquant, une relocation non résolue dans le groupe ou un appel indirect sans cibles prouvées arrête cette sonde au lieu de produire un résultat incomplet.
- Le manifeste du RPX synthétique **produit lors de l’audit par l’analyseur indépendant** a servi d’entrée, sans adresses de fonctions passées à la main : deux fonctions, 28 octets PPC, une relocation d’appel. Le C obtenu a été compilé et exécuté sous Linux x86‑64, avec les **4 099 cas** du banc de liaison. Les **27 tests de régression** passent sur le cloud.
- Pour un fichier local autorisé : `python3 -B compile_group.py fichier.rpx manifeste.json > dossier-local/groupe.c`. Ne pas envoyer un manifeste, le C généré ni les fichiers du jeu sur GitHub. Pas d’accès au PC pendant ce jalon. Pour le prochain essai sur données réelles, il faut seulement le RPX dans un environnement autorisé, pas transférer le WUA entier.

## 14 décembre 2026 · Jalon 10 — Premier groupe de fonctions du vrai Tekken

- Copie privée autorisée du seul RPX, validée sur le cloud : **62 966 080 octets**, exactement le SHA‑256 Europe v16 déjà mesuré. Aucun WUA, aucune ressource et aucun code généré depuis le jeu dans le dépôt.
- Deux symboles réels couvrant **64 octets PPC** : appel direct confirmé de `0x08DF8400` vers `0x08DF63D0`. La sélection a été reconstruite depuis le manifeste de l’analyseur indépendant et a généré le même C que la sélection initiale à partir de la table des symboles ; aucune correction d’adresse dans ces deux fonctions. Le banc x86‑64 Linux a réussi **4 102 entrées** contre une règle attendue écrite séparément, avec comparaison octet par octet de la pile, vérification des registres et rejet d’un pointeur invalide. Ce n’est pas une comparaison avec une exécution réelle sur Wii U.
- Le même groupe et son banc ont été compilés en **PE32+ x86‑64** et vérifiés au niveau du format de fichier. Ce banc PE n’a pas été exécuté sous Windows. Rien n’a été lancé sur le PC de Bryanfury pendant cette vérification.
- Le vrai RPX donne **34 sections, 16 modules d’import et 1 803 220 relocations**. Notre lecteur en classe 1 753 520 vers des symboles locaux, 49 675 vers des imports et 25 vers des symboles non définis, sans appliquer ici l’ensemble du fichier. L’analyseur indépendant relève **92 580 fonctions candidates**, pas toutes traduites et pas toutes prouvées. Son analyse signale **6 370 points où il n’a pas retrouvé une base de table de saut** ; il s’agit d’un diagnostic d’outil, pas d’un nombre de plantages du jeu.
- **Suite retenue :** partir du point d’entrée et classifier les appels nécessaires au démarrage avant de choisir la prochaine instruction ou le premier service Cafe à écrire. Ne pas traiter indistinctement tous les blocs ou les 6 370 alertes.

## 14 décembre 2026 · Jalon 11 — Premier point de contrôle au démarrage réel

- L’entrée `0x08966B7C` a été localisée dans les 88 instructions que l’analyseur associe à la fonction de démarrage. Les deux premiers appels pointent vers `coreinit::OSGetCurrentThread` puis `coreinit::OSIsDebuggerInitialized`. Les branches suivantes peuvent aussi atteindre des symboles optionnels non définis, les pointeurs d’initialisation/nettoyage des exceptions C++, ainsi que `memcpy` et `exit` ; ces chemins ne sont pas encore validés.
- Les **12 premières instructions réelles** ont été traduites et exécutées nativement sur le cloud Linux x86‑64. Le banc a vérifié la pile, l’adresse de retour et les arguments préservés, et s’est arrêté avant la première branche conditionnelle. Les deux imports ont été liés explicitement par site d’appel après vérification des relocations dans le manifeste : le premier renvoie l’adresse invitée d’un contexte de thread de test déjà mappé, le deuxième renvoie « pas de débogueur ». Il ne s’agit pas encore d’un système de threads ou d’un démarrage complet.
- Le code réutilisable gère maintenant un point de contrôle borné à un préfixe droit, refuse les appels non liés et sépare ce résultat d’un vrai retour invité. Les tests de régression passent (dont deux nouveaux pour ce mode).
- Sur GitHub : mécanisme de point de contrôle, interfaces minimales, tests synthétiques et notes. Les données, le préfixe généré et le banc propre au jeu restent dans l’atelier privé. L’étape suivante suit la branche sans débogueur et vérifie les symboles faibles avant de les traiter.

## 14 décembre 2026 · Jalon 12 — Chemin de démarrage sans débogueur

- Le point de contrôle réel avance de `0x08966BAC` jusqu’à `0x08966BFC`. Le code natif exécute les deux choix de branche du chemin sans débogueur et s’arrête devant le premier appel interne qui suit. La paire ADDR16 HA/LO du symbole faible facultatif a été vérifiée sur le manifeste (liaison faible, non défini, valeur et addend à zéro) et résolue à zéro dans la copie du préfixe. Cette règle n’est pas appliquée au hasard à tous les symboles non définis.
- Le banc du vrai préfixe vérifie la pile, LR, les arguments préservés, CR/XER et le chemin pris. Un test inverse (débogueur indiqué présent) s’arrête avec un statut distinct : la voie n’est pas implémentée, et n’est pas ignorée silencieusement. La voie d’initialisation facultative est également interdite si elle était atteinte.
- Le traducteur ajoute `addis`, `addic`, `addic.` (retenue et CR0) et les branches avant contrôlées dans un préfixe. Seuls le mécanisme générique et ses tests synthétiques sont versionnés. Prochaine vérification : l’appel interne rencontré à l’arrêt et ses propres dépendances, toujours sur le cloud.

## 14 décembre 2026 · Jalon 13 — La routine réelle charge les données de démarrage

- Le premier appel direct d’initialisation a été confirmé : `0x08966BFC` vers `0x08966AF8`. Le banc enchaîne le préfixe précédent et cette routine avec le registre LR réglé à l’adresse de retour vérifiée. Il utilise un fragment authentifié du RPX en `.data` et un en `.rodata`, préparés par **sept relocations locales** en mémoire. Aucun calcul fictif n’est utilisé pour choisir la cible du constructeur.
- **À froid**, le code natif lit le verrou initial à zéro, le met à un et charge le pointeur du premier constructeur depuis la vraie table. Il s’arrête à l’instruction de rappel indirect, avec CTR pointant vers `0x02000314`. **Déjà initialisé**, la même routine n’appelle aucun constructeur et revient normalement ; état de la pile, LR et drapeau contrôlés dans les deux cas.
- La table contient **1 091 adresses dans la section de code avant le premier zéro** sur ce RPX. Ce sont des entrées relevées, pas 1 091 fonctions vérifiées. Prochain objectif : prendre le premier constructeur et ses dépendances et éviter les faux retours à zéro sur les services non pris en charge.
- Le mécanisme de checkpoint peut maintenant arrêter un rappel précis tout en autorisant le vrai retour sur un autre chemin. Ajout de `rlwinm` sans mise à jour des conditions et `lwzx`, tests de bornes, de masque et de retour. Les **33 tests de régression** passent sur le cloud. Fichiers et octets du jeu exclus du dépôt.

## 14 décembre 2026 · Jalon 14 — Premier constructeur, deux dépendances ciblées

- Le premier constructeur à `0x02000314` et ses deux appels locaux ont été identifiés dans le RPX vérifié. Sur le cloud, son préfixe traduit a préparé les vraies adresses et arguments jusqu’au premier appel. Le banc a vérifié l’adresse de destination de son trampoline, puis exécuté le prologue de cette première fonction par un transfert de contrôle explicite. Ce chemin atteint la fabrique de données sans utiliser la branche de secours prévue pour un pointeur nul.
- La deuxième fonction appelée a pu être traduite complètement et vérifiée **séparément**, avec son vrai trampoline : elle ajoute l’objet à la liste d’enregistrement et évite de le réinscrire lorsqu’il est déjà en tête. L’emplacement .data de l’objet et la tête .bss ont été chargés depuis le RPX. Le constructeur entier n’est pas encore validé : la première fonction prépare des champs de bits avant d’écrire ses données, et son corps reste à traduire.
- Huit relocations locales ont été appliquées aux plages choisies. Ajouts ciblés au générateur : sauvegarde de plusieurs registres, OR avec mise à jour des conditions, comparaison non signée entre registres et retours conditionnels. Régression cloud : 34 tests Python. Les octets du RPX, le C émis depuis le jeu et les exécutables restent hors du dépôt public.

## 14 décembre 2026 · Jalon 15 — Le premier constructeur s’exécute jusqu’au retour

- Le premier constructeur réel a été exécuté d’un bout à l’autre sous Linux x86‑64 : les quatre appels à travers leurs trampolines, l’écriture des deux blocs de données, l’inscription des deux objets dans la liste et le retour avec pile et registres non volatils préservés. Le banc compare les données produites à une formule indépendante du générateur.
- Deux appels de secours ne sont pas modélisés : allocation lorsque le pointeur d’entrée est nul, traitement d’arguments hors des bornes utilisées au démarrage. Le banc force ces chemins séparément et vérifie qu’ils arrêtent la sonde sans simuler un succès. Le mode normal du traducteur refuse toujours un appel direct non résolu.
- Traduction du chargement multiple et des opérations immédiates de masque et de combinaison recoupée avec la [référence PowerPC IBM](https://www.ibm.com/docs/ssw_aix_71/assembler/assembler_pdf.pdf). Les 35 tests génériques passent. Ni le démarrage entier ni l’exécution du jeu sous Windows ne sont validés. Les fichiers d’entrée et les bancs propres au jeu restent privés.
- Depuis la table réelle, la deuxième entrée utilise les mêmes deux fonctions. Le banc privé l’exécute après la première sans réinitialiser leur état partagé, et vérifie les quatre blocs de données et la chaîne reliant les quatre objets. Le banc choisit encore ces deux entrées explicitement : la boucle originale complète des constructeurs reste à lancer. Le détail des tests et de leurs limites est dans [COUVERTURE-TESTS.md](COUVERTURE-TESTS.md).

## 14 décembre 2026 · Jalon 16 — Appels et sauts locaux séparés

- Nouveau test synthétique écrit d’abord : le traducteur initial n’exposait pas de listes de saut local distinctes. Les nouveaux sauts `bctr` déclarés n’acceptent que des labels de leur propre fonction, sans modification de LR. Ils ne rendent pas les labels appelables avec `bctrl`. Les branches arrière consomment le budget existant.
- Le test vérifie aussi le retour via le LR préservé par un trampoline terminal et l’absence de reprise après une erreur de transfert. La suite de 36 tests passe. La découverte des cibles locales et le classement automatique des fonctions sans retour ne sont pas implémentés.

## 14 décembre 2026 · Jalon 17 — Deux constructeurs appelés par la boucle réelle

- Le banc natif Linux x86‑64 part maintenant de la vraie routine d’initialisation liée à la table réelle. La boucle choisit les deux premières cibles, exécute leurs écritures et enregistrements, puis atteint la troisième et s’arrête explicitement sans l’appeler. Les octets de données attendus, la liste et l’état de contrôle sont vérifiés.
- Un banc avec terminaison juste après les deux entrées vérifie le retour et la restauration de la pile, LR et r31 ; tests distincts du cas déjà initialisé et du budget de boucle. Le drapeau est posé avant les appels par le code original : on ne réutilise donc pas l’état partiellement initialisé pour prétendre poursuivre après un échec.
- Liste de destinations autorisées par site pour les appels indirects. Le test écrit d’abord détecte le manque, puis confirme qu’une fonction connue mais non autorisée à ce site est rejetée. 37 tests génériques passent. Ni le reste de la table, ni le démarrage entier ni l’exécution Windows ne sont validés.

## 14 décembre 2026 · Jalon 18 — La boucle entre dans le troisième constructeur

- Les deux premières écritures et inscriptions du troisième constructeur s’exécutent depuis la vraie boucle. Le banc privé contrôle ces champs, la continuité de la liste d’objets et l’arrêt explicite au premier appel supplémentaire, sans représenter cet arrêt comme un vrai retour.
- Le quatrième constructeur réutilise les fonctions traduites et se termine sur un banc séparé, avec contrôle des champs produits, des inscriptions, de la pile et du retour. Il ne fait pas encore partie du chemin continu. Le début des autres entrées a été inspecté : des dépendances communes se dégagent, mais pas un parcours intégral vérifié.
- Pas de changement du traducteur public à ce jalon. Les données, le code émis et le banc propre au jeu restent privés.

## 14 décembre 2026 · Jalon 19 — Le troisième constructeur atteint le chemin du verrou GHS

- Le premier nouveau trampoline est exécuté depuis la vraie boucle et sélectionne sa cible attendue. Les deux nouveaux prologues sont ensuite sondés séparément : arrêt avant le relais partagé, sauvegardes de pile et adresses de retour vérifiées. Le relais est sondé à son tour jusqu’à l’import `coreinit::__ghsLock`. Le second prologue n’a pas été invoqué par la boucle ; le banc relie les points de contrôle explicitement.
- L’import et le relais compagnon `coreinit::__ghsUnlock` ont été confirmés par leur relocation et leur nom de symbole. Le banc observe r3 = 2 à la limite du relais, sans en déduire un paramètre. [decaf](https://github.com/decaf-emu/decaf-emu/blob/master/src/libdecaf/src/cafe/libraries/coreinit/coreinit_ghs.cpp) fournit une référence de comportement (verrou global sans paramètre), pas une preuve du contrat du RPX ; aucun runtime tiers utilisé.
- Pas de verrou simulé, pas de retour du troisième constructeur, aucun résultat provenant du jeu publié. Prochaine vérification : contrat de synchronisation et chemins de libération avant l’implémentation.

## 14 décembre 2026 · Jalon 20 — Les écritures entre verrou et déverrouillage sont vérifiées

- Deux fragments natifs du jeu, testés séparément entre le retour d’acquisition et l’appel de libération, lisent et mettent à jour chacun leur compteur. Le banc couvre la valeur initiale du RPX, un compteur positif, la limite positive signée et une sentinelle négative. Il vérifie l’écriture et le drapeau de branche, puis s’arrête au même relais de libération dans les deux cas.
- Ni l’acquisition ni la libération n’ont été exécutées ou remplacées ; la boucle principale reste arrêtée au verrou. Les branches après libération et le retour du constructeur restent à traduire. La contre-expertise a été proposée dans [COLLABORATION.md](COLLABORATION.md), sans chevauchement avec le traçage du jeu.

## 14 décembre 2026 · Jalon 21 — Modèle borné d’acquisition et de libération

- Le [manuel MULTI v2021.1](https://community.renesas.com/cfs-file/__key/communityserver-discussions-components-files/259/0576.build_5F00_v800.pdf#page=986) corrobore la signature sans argument et la récursion sur V850/RH850. Cela reste une hypothèse étayée pour Wii U : le RPX charge explicitement 2 avant les relais, sans prouver que l’import le lit.
- Le test synthétique, écrit avant le modèle, vérifie propriété, récursion, libération et absence de modification des registres. Le modèle est volontairement sériel et rejette la contention. Les 38 tests passent.
- Le banc privé appelle le modèle via les deux vrais relais d’import, encadre chacun des deux fragments de mise à jour, et vérifie que le verrou revient à l’état libre. Les frontières sont reliées explicitement dans le banc : ni le verrou du binaire Nintendo ni la boucle complète n’ont été exécutés.

## 14 décembre 2026 · Jalon 22 — Branches après libération et nouveau garde d’initialisation

- Les deux voies du troisième constructeur testées après libération prennent la branche froide avec leurs compteurs authentiques. Les sondes vérifient l’écriture d’un pointeur, puis suivent la cible locale commune jusqu’à un appel qui reçoit r3 = 4 ; le sens de cette valeur n’est pas établi. Avec un compteur simulant le cas chaud, les deux voies sélectionnent la restauration sans modifier ce pointeur ; le code de restauration est vérifié séparément jusqu’avant BLR.
- Le sous-programme suivant, exécuté en sonde distincte, lit un garde d’origine nul, le passe à un et prépare l’appel froid. En démarrage déjà initialisé simulé, il laisse cet état intact et prépare une autre cible avec les arguments contrôlés.
- Bancs privés Linux x86‑64, raccordés à des frontières explicites ; aucun changement du traducteur. Les 38 tests génériques passent. Le parcours continu du troisième constructeur et le système représenté par ces appels restent à valider.

## 14 décembre 2026 · Jalon 23 — Un seul état et un test négatif de libération

- Le banc privé utilise la même instance de verrou, de mémoire et de registres pour la boucle, le premier chemin du troisième constructeur, l’acquisition, l’écriture protégée, la libération et la reprise à froid. Il vérifie l’ordre, le propriétaire et la profondeur. Les raccords entre les fragments utilisent des cibles et adresses de retour contrôlées ; ils restent explicites dans le banc.
- Test négatif : le relais de libération est traversé mais son effet est volontairement omis. Le contrôle échoue, avec propriétaire non nul et profondeur 1, avant la reprise à froid. Le test synthétique vérifie aussi le cas récursif, le reset, le mauvais propriétaire et l’ordre incorrect. Les 39 tests passent.
- Après équilibrage du verrou dans le cas normal, le préfixe d’une nouvelle cible froide est exécuté jusqu’à son premier appel. Identité, préparation des registres et pile vérifiées. La seconde voie du constructeur, son vrai retour et le contrat du binaire Nintendo restent non validés.

## 14 décembre 2026 · Jalon 24 — Allocation et libération identifiées sans simuler leur résultat

- Les paires de relocations d’import du relais d’allocation et du relais de libération concordent entre notre lecteur RPX et nWiiURecomp. Ce dernier confirme également les limites du premier relais et le groupe d’appels du bloc qui y mène. Aucun moteur d’émulation utilisé.
- Banc privé Linux x86‑64 jusqu’au saut terminal : préparation de 204 octets alignés à 8, arrondi d’un autre alignement, destinations distinctes, compteur équilibré, échec sur une case d’import non mappée. Le banc lie les pointeurs à des cases de test mais n’exécute aucun service de tas et ne fabrique pas un résultat d’allocation. [Les déclarations wut](https://github.com/devkitPro/wut/blob/master/include/coreinit/memdefaultheap.h) corroborent les arguments observés.
- Pas de changement du traducteur ; 39 tests génériques vérifiés. Prochain cap : tester réellement une petite allocation en mémoire invitée, puis vérifier l’usage de son résultat par le bloc suivant.

## 14 décembre 2026 · Jalon 25 — Un premier bloc réservé puis transmis au jeu

- L’allocateur borné du banc réserve des octets dans une vraie zone mémoire invitée. Le chemin froid obtient un bloc de 204 octets aligné à 8 et suit sa branche de succès jusque dans la routine qui le reçoit. Le banc d’épuisement produit zéro sans bloc actif ; le code du jeu prend la voie d’échec, écrit zéro et restaure pile et LR jusqu’au point de contrôle avant retour.
- Test synthétique écrit d’abord en échec puis passé : alignement, absence de chevauchement, régions et permissions, épuisement, libération invalide ou double, réutilisation et bord de l’espace invité. Régression : 40 tests.
- Le banc raccorde explicitement des fragments natifs et maintient l’état invité. Ce n’est ni le vrai allocateur Wii U ni un retour continu du troisième constructeur. La prochaine cible est le corps de la routine qui reçoit le bloc.

## 14 décembre 2026 · Jalon 26 — Quatre rappels sur le chemin froid, puis OSInitMutex

- Le parcours du banc garde le même état après allocation ; la routine réceptrice aligne la pile, pose deux drapeaux et enregistre un objet. Un sous-programme poursuit une vraie boucle traduite, qui appelle quatre fois la cible prévue, avec un pas de 3 604 octets. Le banc compare les objets remis à zéro et un témoin adjacent non modifié, puis vérifie la restauration de la pile.
- Les relocations confirment l’import suivant `coreinit::OSInitMutex`. Le banc observe l’adresse attendue, sans exécuter l’import. La provenance de la disposition mémoire du mutex doit être recoupée.
- Le traducteur ajoute `neg` sans OE, `stwux`, `add` sans mise à jour des indicateurs, `cmpw` et une boucle bornée avec rappel explicitement lié. Les nouveaux tests sont d’abord en échec, puis la suite passe (42 tests). Les bancs du jeu restent privés.
- La règle de continuité du verrou et son test négatif sont inchangés : une seule instance d’état, raccords explicites entre fragments. Seule la boucle locale des quatre objets a été exécutée sans découpage par itération. Pas de retour complet du troisième constructeur.

## 14 décembre 2026 · Jalon 27 — Test conditionnel après le mutex, sans faux retour

- Après l’import encore non lié, un banc privé démarre **à l’instruction suivante** dans un état construit pour cette sonde. Le code PPC traduit prépare une allocation de 1 Mio alignée à 64, obtient une zone réellement adossée à l’arène du banc, vérifie la restauration de la pile du relais, puis range début, fin et taille. Une sentinelle montre que ce fragment n’écrit pas dans la zone prévue pour le mutex.
- Ce test ne valide aucune exécution du mutex, ne prolonge pas encore le parcours intégré et n’implique pas que les limites ou les champs du mutex soient connus. Les branches suivantes restent à vérifier. Les 42 tests génériques passent.
- [Mission Astra A-01](COLLABORATION.md#mission-astra-a-01--contrat-dosinitmutex) documentée sur la preuve indépendante du contrat. Dot garde les probes du parcours principal ; aucun code ou artefact du jeu publié.

## 14 décembre 2026 · Jalon 28 — InitMutex branché au parcours de test

- [La note Astra A-01](docs/astra/osinitmutex.md), commit `1c5012d`, a été vérifiée contre ses sources et intégrée telle quelle. Le modèle du banc, distinct du binaire Nintendo, initialise sept mots corroborés et conserve les mots incertains. L’initialisation fait l’objet d’un test de bornes sans modification partielle. Aucun simulateur de threads ajouté.
- Le banc privé enchaîne l’appel réel du jeu avec ce modèle, puis l’allocation suivante de 1 Mio dans la même arène que le bloc initial. Pour les deux variantes de sentinelles dans les mots incertains, mêmes assertions jusqu’au point de contrôle. Les 43 tests synthétiques passent ; le troisième constructeur complet n’est pas encore validé.

## 14 décembre 2026 · Jalon 29 — Retour du segment mémoire et de l’objet suivant

- Le suffixe du segment de 1 Mio exécute les remises à zéro, crée son espace libre initial et remplit ses index. Le banc vérifie les bornes, la taille disponible minorée de l’en-tête, les mots de l’index et le cadre restauré à l’appel suivant du troisième constructeur. La routine suivante enregistre un nouvel objet, utilise deux trampolines vérifiés vers la remise à zéro et le modèle de mutex, puis retourne avec pile et LR restaurés.
- Les instructions entières nécessaires à ce parcours passent les tests synthétiques ciblés et les 44 tests de régression. Le jeu reste testé sur des fragments raccordés ; le troisième constructeur complet n’est pas encore validé et aucun contenu issu du jeu n’est publié.
- La mission A‑02 pour Astra vise la taille du rapport indépendant, pas la réécriture du portage : projeter le rapport vers l’interface de traduction existante et prouver la préservation des cibles et de l’empreinte.

## 14 décembre 2026 · Jalon 30 — Première prise de mutex atteinte

- Le retour du constructeur secondaire est suivi jusqu’à l’allocateur interne, avec maintien du garde et vérification de la liste d’objets. La voie déjà initialisée n’exécute pas son inscription réservée à l’entrée à froid : le banc vérifie ce saut.
- L’allocateur traduit prépare une taille de 84, arrondie à 88 avec alignement 8, et cible le mutex initialisé plus tôt dans la même mémoire. La relocation identifie `coreinit::OSLockMutex`, et la sonde s’arrête devant l’appel. Le propriétaire et le compteur sont encore nuls dans l’état du modèle ; aucune prise n’est simulée.
- Les nouveaux tests vérifient la division non signée, la multiplication basse, le complément du OU et l’arrêt sur division par zéro. 45 tests passent sur le cloud. Pas de retour complet du troisième constructeur.

### Jalon 30, outillage parallèle : projection A-02

La [PR #1](https://github.com/bramsjapan/tekken-tag2-natif/pull/1) permet de projeter le rapport privé (415 510 644 → 7 440 262 octets) vers l’entrée actuelle de `compile_group.py`, sans relever son plafond de 256 Mio. Comparaison exacte des champs retenus de chaque fiche à un décodage indépendant ; groupe réel déjà validé recompilé en C identique puis testé sur Linux x86-64. Aucun nouvel appel système exécuté ; le démarrage reste arrêté devant `OSLockMutex`. Utilisation : `python3 -B tools/project_analysis_manifest.py RAPPORT_PRIVÉ PROJECTION_PRIVÉE`.

### Jalon 31 : première allocation interne protégée vérifiée en sériel

Le banc passe la paire prise/libération et vérifie le retour natif du sous-programme. Taille demandée 84, arrondi 88, bloc séparé du reste de l’espace libre avec vérification du pointeur et des deux en-têtes. La liste des mutex détenus, le propriétaire et la profondeur reviennent à zéro. Le mutant privé qui saute la libération retourne un pointeur mais échoue au contrôle d’équilibrage. Modèle limité à un thread de test et au cas sans attente, sans preuve de parité Nintendo. Dans l’appelant, la deuxième allocation et la prochaine initialisation sont identifiées en statique seulement.

### Jalon 32 : deuxième allocation et retour de la routine

Banc isolé avec état initial du tas reconstruit. Code réel recompilé : les deux allocations se succèdent dans le même état, la seconde est alignée à 32, les quatre opérations de verrou se compensent, le nouveau mutex et son objet sont initialisés, le pointeur est publié et la routine retourne. Le second scénario intercepte une libération volontairement omise avant la publication. La suite du troisième constructeur reste à tester. A‑03 vérifiée sur deux plages du RPX privé et intégrée ; sa sortie n’atteste aucune exécution.

### Jalon 33 : fin de la routine de préparation, sur banc isolé

Après le retour des deux allocations, le banc exécute l’inscription, les deux transferts de 64 bits, les deux initialisations de mutex et les écritures de fin de l’objet. La pile, LR et les non-volatils contrôlés sont restaurés à l’arrêt avant `blr`. Le cadre a été reconstruit pour le banc ; le retour complet du troisième constructeur n’a pas été démontré. Les FPR ne sont utilisés qu’en conteneurs de bits.

### Jalon 34 : le pointeur revient à l’appelant

Le banc privé suit les retours du cadre reconstruit, vérifie que le pointeur de l’objet préparé est enregistré et que le maillon suivant rejoint la tête de la liste. Il atteint l’appel suivant sans l’exécuter. Son premier argument référence un pointeur dont la provenance sur le vrai chemin reste à vérifier. Pas de nouveau code public, ni de conclusion sur le constructeur entier.

### Jalon 35 : branche non nulle justifiée sur le parcours froid

Le prologue réel fixe la base du receveur, dont la case est remplie par la routine précédente. Le sous-programme lit ce pointeur non nul et le transmet par le chemin correspondant aux champs de mode froid observés. Le banc s’arrête au prochain appel. En parallèle, A‑04 remplace une génération privée à l’identique ; le banc est recompilé et repasse. La sortie reste privée.

### Outillage A-05 : contrôle et lancement du banc Windows dissociés

`python3 -B tools/windows_smoke.py` construit et inspecte le banc synthétique x64. Exécuter explicitement avec `--run` nécessite un hôte Windows x64 non émulé et le banc est recompilé localement. Vérifié dans le cloud : compilation et contrôle PE32+ x64, pas de lancement Windows. Cet outillage ne change pas le point atteint au jalon 35.

### Jalon 36 : chemin froid du sous-programme exécuté jusqu’au cadre externe

Le banc privé lit un marqueur froid de l’objet, passe le wrapper d’allocation (quatre octets, alignement huit mesuré dans le wrapper) et réutilise le modèle sériel du tas. Les appels suivants et la restauration du cadre externe sont vérifiés, juste avant le retour. Le troisième constructeur reste en cours et la preuve reste isolée.

### Jalon 37 : publication externe vérifiée

Le banc enregistre la petite allocation dans le vrai receveur d’amont, suit l’appel de finalisation et le saut vers l’épilogue, puis vérifie la pile, LR et les registres au retour vers son appelant. Le point d’arrêt reste sur le vrai chemin du troisième constructeur, qui n’est pas terminé. Les hypothèses du tas et des raccords du banc isolé sont inchangées.

### Outillage A-06 : plan Linux vérifié sur le banc du jalon 37

`python3 -B tools/run_native_probe.py RPX_PRIVÉ PLAN_PRIVÉ` remplace le montage de plusieurs blocs à partir de recettes A‑04. Première comparaison sur le banc du jalon 37 : deux sorties C identiques à leur référence et mêmes assertions et résultats du banc manuel. Les deux tests natifs d’Astra ont été exécutés. Ce résultat valide l’outillage, pas un nouveau jalon de démarrage.

### Profil du lanceur multi-blocs (jalon 37)

Génération 8,22–8,41 s, compilation 2,18–2,27 s, exécution < 4 ms sur deux essais du même banc. Les quatre passages dans `RPX.report()` représentent environ 6,4 s, inclus dans la génération. A‑07 cible les scans redondants en mémoire, sans index persistant ; ce profil ne mesure pas l’avancement du portage.

### A-07 : profil comparatif validé sur le banc du jalon 37

À deux recettes et même environnement, génération réduite de 9,26–10,39 s à 2,48–2,63 s (environ 74 % de temps en moins), quatre scans remplacés par un. Les deux sorties C et le résultat du banc restent identiques. Les validations de chaque recette sont indépendantes : un lot avec un mauvais import est refusé avant compilation. Aucun nouvel appel du jeu validé par cette optimisation.

### Jalon 38 : second passage sans réinitialisation

Sur le banc privé, le même objet construit à froid est réutilisé : le garde est déjà posé, l’objet et la liste d’inscription ne changent pas, et le sous-programme revient avec une seconde petite allocation distincte dans le modèle. Trois nouvelles recettes sont lancées ensemble via A‑06/A‑07. Le démarrage global et le retour du troisième constructeur restent à vérifier.

### A-08 : diagnostic explicite et optionnel

`emit_sparse_functions(..., checkpoint=True, checkpoint_diagnostics=True)` peut signaler au banc le PC, la catégorie et le statut des arrêts couverts. C par défaut et résultats du banc inchangés ; trois tests différentiels et suite Linux complète passés. Sur un bloc réel du jalon 38, comparaison indépendante avec échec de hook injecté puis arrêt volontaire. Rien n’est relancé automatiquement.

### Assurance qualité B-01 : stress du tas synthétique

Fragmentation, double contrainte alignement/capacité de table et séquence déterministe d’allocations/libérations sont vérifiées par une carte d’occupation indépendante. Suite complète : 111 tests. Aucun défaut reproduit par ces essais et aucun changement de modèle. Le dernier jalon de démarrage reste le jalon 38.

### Jalon 39 : entrée dans l’initialisation protégée du compteur

La branche froide est exercée : prise du verrou GHS, demande de 56 octets et premières écritures. Au point d’arrêt, le verrou est encore détenu, et le pointeur du compteur reste nul. La publication, l’incrément et le retour ne sont pas encore vérifiés.

### A-09 : fiche statique à partir d’un diagnostic A-08

`python3 -B tools/explain_probe_stop.py RPX_PRIVÉ ÉVÉNEMENT_JSON` décrit le site sans relancer le banc. Vérifié sur Linux synthétique et sur trois sites privés (appel local, import GHS et instruction sans appel), sans partage d’artefacts du jeu. La suite du compteur reste au jalon 39.

### Jalon 40 : première mise à zéro du compteur sous verrou

Le banc privé exécute le préfixe du premier auxiliaire et reproduit le `memset` de 12 octets par un pont borné, au site de branche sans lien confirmé par relocation. Vérification avec motif non nul et omission volontaire détectée. La suite s’arrête devant le prochain auxiliaire, sans publication et avec le verrou GHS détenu.

### Jalon 41 : initialisation de la chaîne et lecture de longueur sous verrou

B‑05 ajoute `lbzu`. Sur le vrai RPX, la routine de longueur fonctionne isolément, et le banc intégré exécute l’initialisation de l’objet chaîne court puis mesure la source avant l’affectation. Le verrou GHS demeure acquis, le pointeur global n’est pas publié, et la branche qui effectuerait une copie n’a pas été exécutée dans ce banc.

### Jalon 42 : copie dans la chaîne courte, avant terminateur

Le banc passe le contrôle de non-aliasage, le pont de copie d’un octet et l’écriture de la longueur. L’omission volontaire du pont est détectée. L’arrêt est placé avant l’écriture indexée de l’octet nul par `stbx`, encore refusée par le traducteur. Verrou GHS toujours détenu ; compteur non publié.

## 14 décembre 2026 · Jalons 43–44 — retour de l’affectation puis verrou récursif

- **B‑07, [PR #15](https://github.com/bramsjapan/tekken-tag2-natif/pull/15), tête `d51ff8b`.** Écriture du seul octet faible via le contrôle mémoire existant, adresse calculée sur 32 bits, aucun changement de registres. Les quatre nouveaux tests et la suite de 151 tests passent sous Linux. Les scripts de vérification Linux et de format PE x64 passent ; le PE n’a pas été exécuté sous Windows.
- **Jalon 43, banc RPX privé Linux.** Le vrai `stbx` écrit le zéro après le caractère copié. La longueur, la capacité et les octets voisins sont vérifiés. Les deux épilogues traduits restaurent les piles, registres sauvegardés et adresses de retour attendues ; l’appelant consomme l’objet retourné. Le chemin refuse indépendamment l’omission de la copie ou du terminateur. Le verrou GHS modélisé reste détenu, le global encore nul.
- **Jalon 44, même état reconstitué.** La routine suivante lit le garde froid issu du RPX, le passe à 1 et transmet l’adresse vérifiée de la routine de nettoyage. L’appel identifié à `coreinit::__ghsLock` fait passer le modèle sériel du même acteur de profondeur 1 à 2. Le témoin sans deuxième acquisition échoue. Arrêt avant la première instruction affectée par la relocalisation de donnée importée `coreinit::__atexit_cleanup` : la paire HA/LO est identifiée, la génération ordinaire la refuse tant que le symbole n’est pas résolu.
- **Non démontré :** aucun pointeur de nettoyage écrit, aucune table de callbacks exécutée, ni publication du singleton ni libération testées à cette étape. Pas de parité Nintendo pour le verrou, pas de démarrage continu de bout en bout, pas de menu ni d’exécution Windows.

## 14 décembre 2026 · Jalons 45–47 — enregistrement, publication et retour chez l’appelant

- **B‑08** : note [Atlas, PR #16](https://github.com/bramsjapan/tekken-tag2-natif/pull/16) relue et intégrée. Les modèles Cemu et decaf distinguent l’adresse de la donnée exportée et le pointeur qu’elle contient. Ces modèles ne prouvent pas le comportement binaire de Nintendo.
- **45, RPX privé sous Linux** : deux relocalisations à addend nul, vérifiées par module, symbole, emplacement et instruction, ciblent une adresse invitée réservée au banc. Le slot commence à zéro ; un stockage PowerPC traduit y installe un pointeur de répartiteur. Un autre stockage inscrit une adresse différente, celle de la routine de nettoyage, dans une table séparée. Aucun des deux pointeurs n’est appelé. Arrêt contrôlé en lecture seule et refus si l’écriture ou la libération interne est omise. Le premier global du singleton est ensuite publié ; le verrou extérieur reste détenu.
- **46** : mesure de longueur et copie depuis la deuxième source réelle, données de la chaîne et sentinelles vérifiées ; publication dans les deux autres emplacements, retour du singleton et libération complète dans le modèle. Omission de la seconde copie et omission de la libération finale détectées séparément.
- **47** : l’appelant écrit le pointeur du singleton dans le petit objet déjà alloué. Une nouvelle paire acquisition/libération encadre le passage du compteur de références de 2 à 3. Témoin à compteur maximal : pas de débordement à zéro. Omission de la libération de l’appelant détectée. Dernier cadre restauré avec l’adresse de retour vérifiée avant le remplissage de l’objet englobant.
- Le banc reste raccordé sur état reconstitué ; le lien de donnée utilisé est privé et limité à cette paire. Pas d’exécution du nettoyage, d’initialisation intégrale, ni d’exécution Windows. La suite publique Linux totalise 151 tests réussis, option PE activée (inspection du format seulement).
