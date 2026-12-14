# Tekken Tag 2 Natif

Projet expérimental de portage PC à partir de la version Wii U. Le jeu n’est pas encore exécutable.

- [Avancement et étude de faisabilité](PROGRESS.md)
- `sh verify.sh` teste la traduction d’une fonction PowerPC synthétique sur Linux x86-64.
- `sh verify.sh --windows` construit et inspecte aussi le PE de test avec GCC et GNU ld (`i386pep`), sans l’exécuter.
- `sh verify-leaf.sh` exécute le test natif d’une petite routine entière sur Linux x86-64.
- `node inspect-wua.cjs chemin/jeu.wua` examine un dump local en lecture seule (Node 24).

Aucun dump, RPX, contenu du jeu ni exécutable généré n’est versionné.

`python3 -B tests/check_link.py -v` vérifie les quatre relocations PPC et un appel natif entre deux fonctions de test. Utiliser `CHECK_WINDOWS=1` pour contrôler aussi la compilation PE x86-64.

`python3 -B tests/check_rpx.py -v` couvre le trajet RPX synthétique → résolution locale → C → x86-64. `python3 -B rpx_image.py fichier.rpx` analyse un RPX local ; `--apply-local` ne modifie que des copies en mémoire et ne charge pas les imports.

`python3 -B tests/check_branches.py -v` couvre les comparaisons 32 bits et les choix conditionnels dans une fonction compilée en x86-64.

`python3 -B tests/check_stack.py -v` couvre des cadres de pile imbriqués et les lectures/écritures big-endian dans une mémoire bornée.

Voir [la feuille de route](ROADMAP.md) pour l’état des étapes. `python3 -B tests/check_loops_map.py -v` couvre les boucles et la séparation des zones mémoire.

`python3 -B tests/check_indirect.py -v` couvre les appels indirects dirigés vers des fonctions traduites, sans convertir d’adresse invitée en pointeur hôte.

`compile_group.py` relie un manifeste d’analyse à la traduction d’un petit groupe d’appels directs. Voir [le jalon 9](PROGRESS.md) pour les limites et la méthode.
