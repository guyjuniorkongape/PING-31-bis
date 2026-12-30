# Passation de PROBITA V0.5 au groupe PING-31-bis

## Point de départ

L’interface, le moteur Commerce, FastAPI, les comptes locaux, le profil, l’historique et la réplication de test sont disponibles. La plateforme entre en pause fonctionnelle pendant l’intégration du modèle stratégique. Signaler les anomalies reproductibles au groupe avec le numéro de version, le jeu utilisé, les étapes et le résultat attendu. Exclure les secrets, cookies et données privées des captures.

## Installer une copie de travail

Sur Windows x64, installer Git, Python 3.12 et Node.js 24 LTS ou 26. Ouvrir PowerShell.

```powershell
git clone --branch integration/probita-v0.5 --single-branch https://github.com/guyjuniorkongape/PING-31-bis.git PROBITA
Set-Location PROBITA
```

Continuer à la [section 9 du guide](README.md) à partir de `npm.cmd ci --prefix Interface`. Le serveur se trouve à la racine du dépôt. Après la création de l’environnement virtuel et l’installation des paquets, initialiser la source, appliquer le schéma de synchronisation, initialiser la cible, activer `SYNC_MODE=mock` et appliquer la migration V0.5. Le programme `identity.py` crée le premier administrateur de test par saisie masquée. Utiliser l’entreprise affichée et une adresse fictive nouvelle. Ne jamais copier la configuration d’un autre poste.

Pour les lancements suivants, démarrer seulement les bases arrêtées, puis FastAPI et Vite dans deux terminaux selon la section 10. Accéder à http://127.0.0.1:5173. Le bouton **Mode démonstration** permet de consulter les exemples sans créer de compte. Les rapports connectés exigent une session valide.

## Recette à répartir

| Responsable | Vérification attendue |
|---|---|
| Commerce | Suivre la section 11. Jeu 1 doit donner 100 % et 28 signaux. Vérifier les cinq résultats, les exclusions, les factures, la conservation des avis et les exports |
| Interface | Créer deux profils de droits différents, contrôler les menus, les filtres et les versions. Tester le clavier, les fenêtres étroites et la déconnexion |
| Base de données | Contrôler les droits de chaque entreprise. Arrêter la cible de test, modifier un avis, vérifier la sauvegarde locale puis la reprise et la confirmation après redémarrage |
| Stratégie | Choisir un rapport Commerce autorisé et confronter son instantané aux besoins du modèle. Documenter les données manquantes avant de changer le schéma |

Les tests automatisés ont été exécutés. La validation manuelle finale par les membres du groupe reste à effectuer.

## Intégration à préparer

Lire [le contrat à confirmer](STRATEGY_INTEGRATION.md), [les accès](AUTH.md), [l’API](API.md) et [la réplication](SYNC.md). Créer une branche de travail. Introduire le modèle Python derrière un adaptateur utilisant l’analyse Commerce déjà publiée. Définir les résultats avec le groupe avant de relier `save_strategies`, `get_strategies`, la route FastAPI et le service React. Conserver une seule implémentation des règles Commerce.

Décider ensemble du référentiel ISC, des déclencheurs ST, des recommandations S-STRAT, des unités, des sources, de l’impact, de l’effort, des priorités, de la taille de l’entreprise et des motifs de non-analyse. Préciser le lien entre comptes et affectations commerciales, la version du profil utilisée, les droits sur les rapports, le protocole distant et la procédure de récupération.

La réplication Neon, la restauration distante, le CSV complet et le modèle stratégique restent ouverts. Aucun déploiement partagé sans accord préalable sur les accès et un environnement de test séparé. Après intégration, Dongtao Liu coordonnera les finitions de l’interface, les rapports, les tests, le conditionnement de l’application de bureau, l’installateur Windows et la préparation de la livraison V1.0.

Un signal n'est pas une garantie de gain — Potentiels = bornes maximales, non cumulables. La décision reste humaine.
