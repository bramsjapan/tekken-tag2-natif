# Feuille de route · Tekken Tag 2 natif

Mise à jour à chaque résultat vérifié ; journal et commandes de reproduction dans [PROGRESS.md](PROGRESS.md). Aucun fichier du jeu dans GitHub, aucun travail sur le PC sans accord.

| Étape | État | Critère pour la valider |
| --- | --- | --- |
| 1. Identifier le dump | ✅ | Région, version, empreinte du RPX et bibliothèques identifiées : Europe v16. |
| 2. Démontrer la chaîne de recompilation | ✅ | Première mini-routine, corrections d’adresses, appels directs, conditions et pile vérifiés. Compilation PE x64 d’un banc inspectée. |
| 3. Étendre le traducteur et sa mémoire | 🟡 | Boucles, mémoire multizone et appels indirects vers des entrées connues validés ; [audit d’un analyseur Wii U](AUDIT-OUTILS.md) rédigé. Restent notamment les conventions flottantes, les imports système et l’inventaire des instructions manquantes sur du code réel. |
| 4. Recompiler un premier bloc réel | ✅ | Deux fonctions du RPX Europe v16, reliées par un appel interne confirmé, exécutées sur 4 102 cas Linux x86-64. Premier banc PE x64 réel compilé, non lancé sous Windows. |
| 5. Démarrer sans fenêtre | 🟡 | Le chemin sans débogueur entre dans l’initialisation, relit les données réelles et atteint le premier constructeur. Le cas déjà initialisé revient normalement. La boucle réelle appelle les deux premiers constructeurs sur le banc natif cloud, puis initialise les deux premiers objets du troisième avant de s’arrêter au chemin menant au verrou système. Le quatrième est vérifié séparément. |
| 6. Afficher le menu | ⬜ | Adaptation GX2, compilation des shaders, gestion des textures et commandes graphiques. Premier menu interactif affiché. |
| 7. Jouer un combat local | ⬜ | Combat jouable et stable, commandes et audio, puis sauvegarde et rechargement. Finitions et régressions. |
| 8. Livrer un EXE natif Windows x64 | ⬜ | Exécution réellement vérifiée sous Windows, procédure reproductible à partir d’un dump local, puis Setup.exe, sans inclusion du jeu ni émulateur requis. |

**En cours sur le cloud :** vérifier le contrat d’OSInitMutex. La boucle locale initialise quatre objets et restaure sa pile ; ne lier le quatrième constructeur qu’après le retour complet du troisième. Élargir la couverture du traducteur sur les instructions effectivement rencontrées. Le fichier d’origine et les résultats contenant du code du jeu ne sont pas dans le dépôt.

## Risques à traiter avant de promettre un démarrage complet

- **Mémoire :** le modèle actuel vérifie des régions bornées. Définir les droits et la résolution d’adresses à l’échelle des pages, puis éprouver accès aux frontières et piles.
- **Flottants :** tester représentation, arrondis, NaN, zéros signés et sauvegarde des registres du PPC avant de se fier au calcul flottant x86‑64. Pas encore implémenté.
- **Cafe OS :** identifier les imports réellement atteints ; définir leurs contrats (notamment threads, temps et fichiers). Les sondes actuelles ne remplacent pas ces services. Sur l’étape graphique, commencer par un rendu minimal correctement comparé avant de promettre le menu.

**Dernière reprise :** le modèle d’OSInitMutex est désormais branché au banc à raccords explicites. Le suffixe après l’allocation de 1 Mio reste à fermer avant un retour du troisième constructeur.

**Jalon 29 :** deux routines internes supplémentaires rendent la main sur le banc. Continuer la chaîne du troisième constructeur et réduire les raccords explicites. En parallèle, la projection du rapport indépendant doit faciliter la sélection de groupes sans augmenter la limite du traducteur.

**Jalon 30 :** le chemin atteint la première prise d’`OSMutex` dans l’allocateur interne. La prochaine cible est le contrat de prise et de libération sur le parcours sériel, avant tout test de concurrence.

**Jalon 31 :** le premier appel à l’allocateur interne revient sur le banc après une paire prise/libération du même mutex. Le modèle est sériel. Poursuivre la deuxième allocation, puis la suite du troisième constructeur ; le démarrage sans fenêtre n’est pas encore validé.

**Jalon 32 :** le sous-programme d’allocation termine ses deux demandes et publie le nouvel objet sur un banc isolé repris à l’état du tas attendu. Le démarrage complet reste non validé. Prochaine vérification : reprise du troisième constructeur après ce retour, arrivée au premier transfert via registres flottants.

**Jalon 33 :** la routine préparant l’objet restaure son cadre et atteint l’instruction de retour sur banc isolé. Les transferts via FPR conservent les bits ; le retour intégré du troisième constructeur reste à démontrer.

**Jalon 34 :** après les raccords du banc isolé, l’objet est enregistré chez l’appelant et le prochain appel est atteint. En vérifier les données d’entrée avant de tester sa branche réelle.

**Jalon 35 :** le pointeur enregistré est retrouvé puis relu par le vrai appel ; la branche non nulle en mode froid conduit au sous-programme suivant. Les étapes restent vérifiées sur un banc isolé, pas depuis l’entrée du jeu.

**Jalon 36 :** la routine du parcours froid et ses auxiliaires reviennent sur le banc. Le cadre externe atteint son retour vers le contexte du troisième constructeur. L’allocation hôte reste un modèle de test ; le prochain raccord doit reprendre l’initialisation après ce retour.

**Jalon 37 :** le résultat de la petite allocation remonte jusqu’au receveur externe et le banc atteint son retour. Il reste des appels et écritures du troisième constructeur avant de rejoindre la boucle.

**Jalon 38 :** le deuxième passage réutilise l’objet du premier et revient sur le banc. Le prochain appel reste à vérifier ; le troisième constructeur n’est pas encore revenu à la boucle.
