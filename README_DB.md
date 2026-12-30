# Données Commerce V0.5

Le schéma métier du groupe s’applique aux deux instances de recette. [SYNC.md](SYNC.md) décrit les tables complémentaires. La source possède aussi [les sessions locales](MIGRATION05.md). Les mots de passe et les profils ne sont pas répliqués. Garder DB_MODE=local. La configuration de la base partagée ne fait pas partie de cette recette.

## Tables métier

| Tables | Contenu |
|---|---|
| `tenants`, `users`, `sales_assignments` | Entreprises, utilisateurs et affectations commerciales |
| `products`, `customers`, `price_grids` | Produits, clients et tarifs contractuels |
| `import_batches`, `invoice_lines` | Lots importés et lignes de factures |
| `analysis_runs`, `indicators`, `signals` | Analyses, indicateurs et signaux |
| `strategies`, `status_history`, `audit_logs` | Stratégies, changements de statut et journal d’audit |
