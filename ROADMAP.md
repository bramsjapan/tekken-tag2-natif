# Feuille de route · Tekken Tag 2 natif

Mise à jour à chaque résultat vérifié ; journal et commandes de reproduction dans [PROGRESS.md](PROGRESS.md). Aucun fichier du jeu dans GitHub, aucun travail sur le PC sans accord.

| Étape | État | Critère pour la valider |
| --- | --- | --- |
| 1. Identifier le dump | ✅ | Région, version, empreinte du RPX et bibliothèques identifiées : Europe v16. |
| 2. Démontrer la chaîne de recompilation | ✅ | Première mini-routine, corrections d’adresses, appels directs, conditions et pile vérifiés. Compilation PE x64 d’un banc inspectée. |
| 3. Étendre le traducteur et sa mémoire | 🟡 | Boucles, mémoire multizone et appels indirects vers des entrées connues validés ; [audit d’un analyseur Wii U](AUDIT-OUTILS.md) rédigé. Restent notamment les conventions flottantes, les imports système et l’inventaire des instructions manquantes sur du code réel. |
| 4. Recompiler un premier bloc réel | ✅ | Deux fonctions du RPX Europe v16, reliées par un appel interne confirmé, exécutées sur 4 102 cas Linux x86-64. Premier banc PE x64 réel compilé, non lancé sous Windows. |
| 5. Démarrer sans fenêtre | 🟡 | Le chemin sans débogueur entre dans l’initialisation, relit les données réelles et atteint le premier constructeur. Le cas déjà initialisé revient normalement. La boucle réelle appelle les deux premiers constructeurs sur le banc natif cloud. Le banc isolé du troisième a vérifié la préparation puis le réemploi de l’objet (jalon 38). Le troisième n’a pas encore rendu la main à la boucle ; le quatrième est vérifié séparément. |
| 6. Afficher le menu | ⬜ | Adaptation GX2, compilation des shaders, gestion des textures et commandes graphiques. Premier menu interactif affiché. |
| 7. Jouer un combat local | ⬜ | Combat jouable et stable, commandes et audio, puis sauvegarde et rechargement. Finitions et régressions. |
| 8. Livrer un EXE natif Windows x64 | ⬜ | Exécution réellement vérifiée sous Windows, procédure reproductible à partir d’un dump local, puis Setup.exe, sans inclusion du jeu ni émulateur requis. |

**Prochaine vérification :** suivre l’appel qui précède la mise à jour du compteur sous verrou dans le troisième constructeur. Maintenir les distinctions entre banc isolé, modèle de service et exécution intégrée. Aucun fichier du jeu ni banc privé n’est publié.

## Risques à traiter avant de promettre un démarrage complet

- **Mémoire :** le modèle actuel vérifie des régions bornées. Définir les droits et la résolution d’adresses à l’échelle des pages, puis éprouver accès aux frontières et piles.
- **Flottants :** tester représentation, arrondis, NaN, zéros signés et sauvegarde des registres du PPC avant de se fier au calcul flottant x86‑64. Les transferts 64 bits bruts via FPR sont déjà vérifiés sur le banc ; le calcul flottant et le FPSCR ne sont pas encore implémentés.
- **Cafe OS :** identifier les imports réellement atteints ; définir leurs contrats (notamment threads, temps et fichiers). Les sondes actuelles ne remplacent pas ces services. Sur l’étape graphique, commencer par un rendu minimal correctement comparé avant de promettre le menu.


Pour le détail chronologique des jalons, voir [le journal](JOURNAL-IA.md) et [les progrès vérifiés](PROGRESS.md).

**Jalon 39 :** prise du verrou et première allocation de l’initialisation du compteur vérifiées sur le banc. Publication, libération et retour restent à vérifier.
