# Couverture vérifiée des tests

Cette liste distingue les cas exécutés, les refus intentionnels et les zones non couvertes. Un banc synthétique ne valide pas à lui seul un chemin du jeu.

| Fichier | Ce que le banc vérifie | Ce qu’il ne démontre pas |
| --- | --- | --- |
| `check_branches.py` | `cmpwi` signé contre −1 dans CR0, `cmplwi` non signé contre 65535 dans CR3 ; branches prises et non prises, égalité, bornes du signe, propagation de SO depuis XER ; conservation des six autres champs CR. Refus des branches hors fonction, absolues, avec lien ou d’une forme BO non prise en charge. | Pas les huit champs testés un par un, pas les combinaisons CR+CTR, pas l’ensemble des opérations logiques CR. |
| `check_loops_map.py` | `bdnz` pour des compteurs positifs, délai maximal en nombre de retours arrière, sous-dépassement du CTR nul ; branche `bdz` en avant prise et non prise. Copies entre zones, trous, tronquage, chevauchement, débordement de la carte, droits de lecture/écriture et état absent. | Pas de boucles imbriquées ni de condition CR+CTR ; pas de mémoire paginée, d’exceptions invitées ni de concurrence. |
| `check_indirect.py` | Deux cibles de rappel choisies depuis une table en mémoire, bits bas de CTR ignorés, LR à l’entrée du rappel et après retour, cible interne ou inconnue rejetée ; branche terminale et limite d’une récursion indirecte. | Pas de récupération automatique des tables de saut, ni de branchement indirect générique au milieu d’une routine. |
| `check_stack.py` | Appel imbriqué avec deux cadres, sauvegarde/restauration de LR et r1, chaînage de pile gros-boutiste et protection des octets sentinelles. `lwzu` valide, échec sur lecture mal alignée/hors zone et sans mise à jour des registres ; encodages de base invalides refusés. | Pas d’ABI flottante/vectorielle, d’arguments variadiques ni de remontée d’exceptions. |
| `check_link.py` | Relocations ADDR32, LO/HA à retenue et REL24 aux limites signées/au retour d’adresse sur 32 bits ; préservation du bit lien, rejet des chevauchements, adresses mal alignées, conversions non résolues et récursion directe. Appel local synthétique lancé sous Linux ; option Windows : en-tête PE vérifié, pas d’exécution. | Pas de résolution générale des imports ni de test Windows à l’exécution. |
| `check_rpx.py` | Image RPX synthétique : en-tête Cafe, FILEINFO, compression, fichiers et symboles bornés, BSS initialisée à zéro, relocations résolues seulement sur une copie ; appel à travers le code extrait et immutabilité du fichier passé en ligne de commande. | Pas de couverture exhaustive du format, ni de chargement complet d’un RPX commercial. |
| `check_packed_probe.py` | Rotation avec insertion et masque qui reboucle, mise à jour CR0/SO, OR immédiat ; lecture de plusieurs registres et vérification qu’une lecture tronquée ne modifie aucun registre du lot. Appel indisponible : refus en mode normal et arrêt explicite dans une sonde qui le déclare. | Pas de tous les encodages possibles ni de simulation d’une exception mémoire Wii U. |

## Quelle chaîne utilise quel test ?

- `translate.py` est le prototype autonome pour petits blocs linéaires. `verify-leaf.sh` exécute une addition signée immédiate avec débordement sur 32 bits et vérifie les autres registres. Cela **ne valide pas** les fonctions du RPX ni les deux autres instructions reconnues par ce script.
- Les jalons du vrai RPX passent par `rpx_image.py`, `ppc_link.py` et leurs bancs privés. Le journal public décrit les assertions vérifiées sans publier le code ni les données issus du jeu. Avant chaque extension, écrire un test ciblé et constater son échec sur la version précédente, puis relancer la suite en plus du banc du jalon. Au prochain point de contrôle, relier chaque résultat « validé » au test correspondant et distinguer exécution, inspection et hypothèse.

Commande de revue : `CHECK_WINDOWS=1 python3 -B -m unittest discover -s tests -p 'check_*.py'` ; prototype séparé : `sh verify-leaf.sh`.
