# Feuille de route · Tekken Tag 2 natif

Mise à jour à chaque résultat vérifié ; journal et commandes de reproduction dans [PROGRESS.md](PROGRESS.md). Aucun fichier du jeu dans GitHub, aucun travail sur le PC sans accord.

| Étape | État | Critère pour la valider |
| --- | --- | --- |
| 1. Identifier le dump | ✅ | Région, version, empreinte du RPX et bibliothèques identifiées : Europe v16. |
| 2. Démontrer la chaîne de recompilation | ✅ | Première mini-routine, corrections d’adresses, appels directs, conditions et pile vérifiés. Compilation PE x64 d’un banc inspectée. |
| 3. Étendre le traducteur et sa mémoire | 🟡 | Boucles, mémoire multizone et appels indirects vers des entrées connues validés ; [audit d’un analyseur Wii U](AUDIT-OUTILS.md) rédigé. Restent notamment les conventions flottantes, les imports système et l’inventaire des instructions manquantes sur du code réel. |
| 4. Recompiler un bloc réel | ⬜ | Résoudre un appel interne réel, comparer résultats et état des registres/mémoire, avec RPX disponible dans un environnement autorisé. |
| 5. Démarrer sans fenêtre | ⬜ | Atteindre une étape initiale stable avec imports nécessaires pris en charge : mémoire, fichiers, temps, threads et services de démarrage. |
| 6. Afficher le menu | ⬜ | Adaptation GX2, compilation des shaders, gestion des textures et commandes graphiques. Premier menu interactif affiché. |
| 7. Jouer un combat local | ⬜ | Combat jouable et stable, commandes et audio, puis sauvegarde et rechargement. Finitions et régressions. |
| 8. Livrer un EXE natif Windows x64 | ⬜ | Exécution réellement vérifiée sous Windows, procédure reproductible à partir d’un dump local, puis Setup.exe, sans inclusion du jeu ni émulateur requis. |

**En cours sur le cloud :** étape 3, vérifiée par petits bancs indépendants. L’étape 4 reste à débloquer côté accès au RPX, pas côté autorisation de lancement sur le PC.
