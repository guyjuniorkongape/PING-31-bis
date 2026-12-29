# PROBITA · Commerce V2 — PostgreSQL sur Neon

La base partagée `probita` est déjà prête. Utilisez uniquement des données fictives. Pour consulter les tables, passez directement à la section 3.

## 1. Configurer le backend

Après avoir installé les dépendances du projet, ouvrez PowerShell à la racine du dépôt. Docker et pgAdmin ne sont pas nécessaires.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Vérifiez ces lignes dans `.env` et complétez la dernière avec le mot de passe de `probita_api` obtenu auprès du responsable du backend.

```dotenv
DB_MODE=cloud
NEON_HOST=ep-wandering-sky-bhnno4gw.c-10.eu-central-1.aws.neon.tech
NEON_API_PASSWORD=
```

Gardez ce secret côté serveur. Ne le copiez ni dans Git, ni dans `.env.example`, ni dans le frontend.

## 2. Vérifier la connexion

Dans l’environnement Python du projet, lancez cette commande en lecture seule.

```powershell
python test_repository.py --api
```

Vérifiez que la sortie indique `DB_MODE=cloud`, `probita` et `probita_api`, puis affiche `Connexion API OK - RLS active, aucun tenant par défaut`.


## 3. Consulter les tables

Avec un compte autorisé, ouvrez la [console Neon](https://console.neon.tech/), projet `probita`, branche `production`. Dans **Postgres database → Tables → probita → public**, sélectionnez une table. **Data** affiche les lignes et **Structure** les colonnes, leurs types et la clé primaire.

| Tables | Contenu |
|---|---|
| `tenants`, `users`, `sales_assignments` | Entreprises, utilisateurs et affectations commerciales |
| `products`, `customers`, `price_grids` | Produits, clients et tarifs contractuels |
| `import_batches`, `invoice_lines` | Lots importés et lignes de factures |
| `analysis_runs`, `indicators`, `signals` | Analyses, indicateurs et signaux |
| `strategies`, `status_history`, `audit_logs` | Stratégies, changements de statut et journal d’audit |
