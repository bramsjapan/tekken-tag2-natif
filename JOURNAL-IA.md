# Journal de sessions — Tekken Tag Tournament 2 natif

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
