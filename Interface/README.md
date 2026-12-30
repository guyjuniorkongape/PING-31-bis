# Interface PROBITA V0.5

Application React et TypeScript construite avec Vite. Elle présente les analyses Commerce, leur qualité, les opportunités, les historiques et le statut des deux bases. Les pages de stratégie en mode connecté attendent le modèle du groupe.

## Installation et démarrage

Depuis la racine du dépôt, effectuer d’abord [l’installation du serveur et des bases](../README.md). Ouvrir un autre terminal PowerShell pour l’interface.

```powershell
Set-Location Interface
npm.cmd ci
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Ouvrir http://127.0.0.1:5173. L’API utilise http://127.0.0.1:8000. Conserver le même nom d’hôte pour les cookies. Aucun secret ni paramètre de base ne doit être placé dans les variables Vite.

## Parcours

- Saisir le numéro de l’entreprise, l’adresse fictive et le mot de passe créés selon [AUTH.md](../AUTH.md). La session est revalidée au rechargement. Le menu dépend des permissions contrôlées par l’API.
- Vérifier le profil et ouvrir **Importation des données**. Utiliser les classeurs originaux de `jeux_test`. Après une correction, confirmer la nouvelle version uniquement si les différences sont attendues.
- Examiner les motifs d’exclusion et les signaux. Cliquer sur le périmètre ou **Détail** pour voir les lignes sources et le suivi. L’historique permet de rouvrir un rapport. Les deux CSV sont accessibles depuis les résultats et le PDF depuis une fiche via l’impression.
- Dans **Paramètres**, distinguer la disponibilité des bases, l’état de chaque rapport et l’historique des incidents. La cible est locale.
- **Mode démonstration** charge les cinq JSON de `public/commerce`. Les avis temporaires et les exemples stratégiques n’écrivent rien en base.

## Développement

`src/App.tsx` organise les routes et la restauration de session. `src/layouts` contient la navigation. `src/pages` regroupe les vues. `src/services` gère les appels authentifiés, les rapports, les exports et la synchronisation. Les contrats se trouvent dans `src/types`. Pour la suite, consulter [le projet de contrat Stratégie](../STRATEGY_INTEGRATION.md).

```powershell
npm.cmd run build
npm.cmd run lint
```

La construction produit `dist`. La recette Chrome est décrite dans [MIGRATION05.md](../MIGRATION05.md). Vérifier aussi manuellement les menus, les boîtes de dialogue, la navigation au clavier et les tableaux sur écran étroit.
