# PROBITA — Module Commerce & Stratégie Commerciale

**V0.5 — Authentification, sécurité, gestion des données et optimisation de l’interface**

[Passation au groupe](HANDOVER.md) · [API](API.md) · [Accès](AUTH.md) · [Migration](MIGRATION05.md) · [Synchronisation](SYNC.md) · [Contrat Stratégie](STRATEGY_INTEGRATION.md)

## 1. Présentation du projet

Le projet PING-31-bis aide une équipe commerciale à repérer, dans ses factures de vente, des situations qui méritent une vérification. Le module Commerce relie les prix observés aux clients, aux coûts des produits et aux tarifs contractuels. Chaque signal renvoie aux lignes qui l’expliquent. Le futur module Stratégie utilisera ces éléments pour proposer des actions justifiées.

## 2. État actuel du projet

La V0.5 réunit l’interface React, le moteur Commerce Python, FastAPI et PostgreSQL. La connexion locale, les autorisations et le cloisonnement des entreprises sont opérationnels. Le stockage hybride a été testé avec deux instances PostgreSQL sur **un seul ordinateur**. Le modèle stratégique reste à intégrer. La livraison actuelle fonctionne dans un navigateur. Le conditionnement en application de bureau viendra après l’intégration des modules.

## 3. Fonctionnalités disponibles

| Parcours | Actions possibles |
|---|---|
| Connexion et comptes | Ouvrir ou fermer une session, changer son mot de passe, administrer les utilisateurs et leurs droits selon son rôle |
| Profil entreprise | Consulter ou modifier la raison sociale, le secteur, l’effectif et le chiffre d’affaires annuel. Une valeur absente reste « Non renseigné » |
| Importation | Sélectionner un classeur Excel, vérifier le format, confirmer une correction, consulter le DQ, les exclusions et les motifs de rejet |
| Résultats | Examiner SR001 à SR016, le périmètre, la confiance et le potentiel maximal. Rechercher un produit ou un client et filtrer par règle, confiance, statut ou avis |
| Opportunités | Ouvrir une fiche, retrouver les factures, enregistrer un statut et un avis, consulter l’auteur et la date de chaque modification |
| Historique | Rechercher un fichier ou un numéro de rapport, filtrer par date, DQ minimal et synchronisation, trier, parcourir dix lots par page et rouvrir une version |
| Export | Télécharger les signaux et le rapport qualité en CSV. Imprimer la fiche d’opportunité en PDF depuis le navigateur |
| Stockage | Consulter l’enregistrement de chaque rapport, les tentatives, les échecs résolus, les conflits et les reprises automatiques ou manuelles |
| Démonstration | Parcourir cinq rapports statiques et des exemples de présentation stratégique sans compte ni écriture métier |

Les versions corrigées conservent leurs instantanés. Les suivis de même `business_key` restent partagés entre versions d’une entreprise. Un nouvel import identique au dernier lot reconnu peut réutiliser le rapport existant.

## 4. Architecture technique

```mermaid
flowchart LR
  U[Utilisateur] --> I[React · TypeScript · Vite]
  I -->|HTTP local et cookie| A[FastAPI]
  I --> D[Rapports statiques de démonstration]
  A --> M[Moteur Commerce Python]
  M --> R[Repository]
  A --> R
  R --> P[(PostgreSQL local · RLS)]
  P -->|Même transaction| O[Transactional Outbox]
  O --> W[Travailleur FastAPI]
  W --> T[(PostgreSQL de test sur le même poste)]
  T -->|Accusé de réception| W
  W -->|Confirmation| O
  A -.-> S[Stratégie commerciale · à intégrer]
```

L’API contrôle les droits. Le moteur produit les résultats. Le dépôt Python gère les versions et les transactions. Les politiques PostgreSQL de sécurité au niveau des lignes (RLS) limitent les lectures et écritures à l’entreprise active.

## 5. Architecture hybride des bases de données

L’application enregistre d’abord le rapport ou le suivi dans la base source. La transaction inscrit aussi un événement dans `sync_outbox` si le classeur original figure sur la liste des cinq empreintes autorisées et si l’entreprise est celle de la source configurée. Un rapport rejeté ou une démonstration ne déclenche aucun envoi.

Toutes les cinq secondes, un processus de l’API traite au plus 25 événements dans l’ordre. Si la cible tombe en panne, le travail local continue. L’attente entre deux tentatives augmente de 5 à 300 secondes. La file survit à la déconnexion et au redémarrage. La cible enregistre le résultat et son reçu ensemble. L’UUID et la vérification du reçu permettent de répéter une tentative après une interruption sans dupliquer l’écriture. Une divergence de versions suspend la file et exige une vérification humaine.

| État | Sens |
|---|---|
| `local` | Rapport local hors file |
| `pending` | Traitement en attente |
| `failed` | Écriture distante non confirmée |
| `conflict` | Versions divergentes, file suspendue |
| `synced` | Envoi confirmé, suivis associés compris |

La disponibilité d’une base ne prouve pas l’enregistrement d’un rapport. Vérifier séparément `local_saved`, `cloud_saved` et les suivis. Une panne historique peut être résolue. La seconde instance simule le cloud sur le même disque. Elle ne protège pas contre la perte du poste. Neon a uniquement fait l’objet d’un contrôle technique antérieur en lecture seule. La synchronisation réelle et la restauration depuis le cloud restent à développer.

## 6. Authentification et sécurité

Le serveur vérifie l’entreprise et le compte actif, puis le mot de passe avec scrypt et un sel aléatoire. La session révocable expire après huit heures. Le navigateur reçoit un cookie HttpOnly et SameSite Strict. Seule l’empreinte du jeton est conservée en base. La connexion est limitée à dix tentatives par minute et par processus. Les POST exigent une origine autorisée et un en-tête spécifique. L’API vérifie les permissions dans le contexte de la session. Les modifications de comptes, de profil et de suivi alimentent l’audit.

Le mode démonstration lit les fichiers statiques. Son indicateur navigateur ne confère aucun droit sur l’API. Les secrets restent côté serveur. Utiliser uniquement des données synthétiques et un poste privé en HTTP local. Aucun test d’intrusion indépendant ni certification de sécurité en production.

## 7. Rôles et permissions

| Droit | ADMIN_CLIENT | HABILITE_MARGES | STANDARD | ADMIN_PLATEFORME |
|---|---|---|---|---|
| Profil en lecture et mot de passe personnel | Oui | Oui | Oui | Pas de connexion entreprise |
| Profil en écriture, comptes, lecture de l’audit | Oui | Non | Non | Non |
| Import et analyse | Oui | Si `can_import` | Non | Non |
| Rapport, historique, opportunités, suivi et export | Oui | Oui | Non | Non |
| État et historique de synchronisation | Oui | Oui | Non | Non |
| Déclenchement manuel et reprise | Entreprise source uniquement | Non | Non | Non |

Le groupe doit confirmer le lien entre `sales_assignments` et `users` avant d’ouvrir une vue par portefeuille client. Le nom du représentant seul ne suffit pas.

## 8. Structure du projet

```text
.
├── README.md, HANDOVER.md
├── Interface/
│   ├── src/                 pages, routes, services, types, mises en page
│   ├── public/commerce/     cinq rapports statiques et modèle Excel
│   └── package.json, package-lock.json, README.md
├── api.py, identity.py, sync_service.py
├── probita_commerce/    moteur, règles, qualité et Repository
├── database/            schéma du groupe, outbox, reçus, v05 et v05_down
├── jeux_test/           cinq classeurs de recette
├── local_db.py, sandbox_db.py, migrate05.py
├── main.py, requirements.txt, .env.example
├── test_recette.py, test_repository.py, check05.py
├── check_api.py, check_sync.py, check_ui.py
└── SERVEUR.md, README_DB.md, API.md, AUTH.md, SYNC.md, MIGRATION05.md, STRATEGY_INTEGRATION.md
```

Le serveur Python reste à la racine avec le moteur Commerce du groupe. Voir [SERVEUR.md](SERVEUR.md). La branche d’intégration reprend la couche PostgreSQL proposée dans [la PR nº 1](https://github.com/guyjuniorkongape/PING-31-bis/pull/1). Les deux dépôts doivent utiliser leurs propres bases locales.

## 9. Installation et configuration

### Préparer Windows x64

Installer Git pour Windows, Python 3.12 x64 avec `pip`, `venv` et le lanceur `py`, ainsi que Node.js 24 LTS ou 26 avec npm. Ouvrir PowerShell dans un dossier accessible en écriture. Vérifier `git --version`, `py -3.12 --version`, `node --version` et `npm.cmd --version`. Si le lanceur est absent, remplacer `py -3.12` par le chemin d’un interpréteur Python 3.12 installé. Le paquet npm ci-dessous fournit PostgreSQL 16 pour Windows x64. Docker, pgAdmin et un compte Neon ne sont pas requis.

### Cloner et installer les dépendances

```powershell
git clone --branch integration/probita-v0.5 --single-branch https://github.com/guyjuniorkongape/PING-31-bis.git PROBITA
Set-Location PROBITA
npm.cmd ci --prefix Interface
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd install --prefix .local --ignore-scripts --no-audit --no-fund @embedded-postgres/windows-x64@16.16.0-beta.19
```

### Initialiser une seule fois

Continuer dans le répertoire du serveur. Vérifier que les ports 55432 et 55433 sont libres. Si une configuration ou un cluster existe déjà, arrêter ici et consulter [la migration](MIGRATION05.md). **Ne pas créer de fichier .env à la main**. Le modèle .env.example sert à documenter les variables. Les scripts génèrent les secrets.

```powershell
.\.venv\Scripts\python.exe local_db.py init
.\.venv\Scripts\python.exe sandbox_db.py migrate
.\.venv\Scripts\python.exe sandbox_db.py init
Add-Content -Path .env -Value 'SYNC_MODE=mock' -Encoding ascii
.\.venv\Scripts\python.exe migrate05.py up
.\.venv\Scripts\python.exe test_repository.py --api
.\.venv\Scripts\python.exe identity.py
```

Exécuter les lignes une à une et interrompre la procédure au premier échec. La première commande crée et démarre la source, applique `tables.sql`, `indexes.sql`, `security.sql` et `seed.sql` et configure l’entreprise synthétique. La deuxième ajoute la file et les tentatives. La troisième crée et démarre la cible avec ses propres identifiants et ses reçus. La ligne suivante active uniquement la simulation. La migration V0.5 ajoute les sessions à la source. Le contrôle en lecture seule vérifie la RLS sans entreprise par défaut.

Le dernier programme demande une adresse fictive nouvelle, le nom du premier administrateur et deux saisies masquées du mot de passe (12 à 128 caractères). Conserver le numéro d’entreprise affiché. Aucun compte de connexion n’est livré. Les deux bases fonctionnent déjà après l’initialisation. Passer directement aux terminaux de l’API et de l’interface.

## 10. Démarrage de l’application

Après un redémarrage de Windows, depuis la racine du dépôt, ne lancer que les instances arrêtées. Utiliser `Get-NetTCPConnection -State Listen -LocalPort 55432,55433,8000,5173 -ErrorAction SilentlyContinue` pour identifier les ports occupés.

```powershell
.\.venv\Scripts\python.exe local_db.py start
.\.venv\Scripts\python.exe sandbox_db.py start
```

**Terminal A**, dans le répertoire du serveur déjà ouvert à l’étape 9 ou ci-dessus.

```powershell
.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000
```

**Terminal B**, depuis la racine du dépôt.

```powershell
Set-Location Interface
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

| Service | Adresse |
|---|---|
| PostgreSQL source | `127.0.0.1:55432` |
| PostgreSQL de test | `127.0.0.1:55433` |
| FastAPI | http://127.0.0.1:8000/health |
| Documentation | [API.md](API.md). http://127.0.0.1:8000/docs est désactivé dans cette version |
| Interface | http://127.0.0.1:5173 |

Utiliser 127.0.0.1 pour les deux services HTTP. Conserver les deux terminaux ouverts. Pour arrêter, faire Ctrl+C dans chacun puis exécuter `.\.venv\Scripts\python.exe sandbox_db.py stop` et `.\.venv\Scripts\python.exe local_db.py stop` dans le répertoire du serveur. Ne jamais relancer `init` pour corriger un échec de démarrage.

## 11. Guide de validation

1. Créer le premier administrateur comme indiqué à l’étape 9. Se connecter avec son numéro d’entreprise. Modifier le secteur dans **Profil entreprise**, enregistrer et vérifier l’accueil après rechargement.
2. Dans **Gestion des utilisateurs**, créer un compte STANDARD et un HABILITE_MARGES. Vérifier l’absence des rapports pour STANDARD et l’effet de `can_import` pour le second compte. Revenir au compte administrateur.
3. Dans **Importation des données**, charger `jeux_test/jeu_1_modele.xlsx`. Vérifier le DQ et les signaux. Ouvrir une opportunité, contrôler les lignes de facture, enregistrer le statut « En cours » et un avis. Recharger et contrôler l’historique.
4. Exporter les deux CSV depuis les résultats. Dans une fiche, choisir **Exporter en PDF**, puis l’imprimante PDF du navigateur.
5. Essayer les autres classeurs. En cas de correction attendue, confirmer la nouvelle version. Rechercher un rapport par fichier puis par numéro. Filtrer par date, qualité et état. Alterner les jeux pour dépasser dix lots et tester la page suivante. Rouvrir une ancienne version.
6. Dans **Paramètres**, attendre les confirmations. Dans un troisième terminal du serveur, arrêter uniquement la cible avec `.\.venv\Scripts\python.exe sandbox_db.py stop`. Modifier un suivi. Vérifier le stockage local et l’attente ou l’échec temporaire. Relancer avec `.\.venv\Scripts\python.exe sandbox_db.py start`. Attendre la reprise ou utiliser la commande de relance dans l’interface. Vérifier les reçus et l’incident résolu.
7. Se déconnecter et essayer une page protégée. Ouvrir **Mode démonstration** et vérifier que les rapports statiques restent disponibles sans historique réel, administration ni synchronisation.

| Classeur | DQ attendu | Signaux |
|---|---:|---:|
| Jeu 1 | 100 % | 28 |
| Jeu 2 | 99,1 % | 28 |
| Jeu 3 | 81,7 % | 14 |
| Jeu 4 | 57,4 % | 15 |
| Jeu 5 | Rejet R-ENT-1 | 0 |

Il manque `customer_id` et `unit_price_net` dans le jeu 5. Le rejet complet est attendu.

## 12. Intégration du module Stratégie Commerciale

Le moteur, les rapports historisés, le profil, les signaux, les contrôles d’accès, les pages et les tables de stratégie sont disponibles. Le groupe doit valider [le contrat proposé](STRATEGY_INTEGRATION.md). Relier un module Python à l’instantané Commerce autorisé, définir les entrées et sorties avec le groupe, vérifier les méthodes du Repository, puis exposer une route FastAPI et un service TypeScript. Couvrir les cas de données absentes et les anciennes versions. Les ISC, ST, S-STRAT, l’adaptation à la taille, l’impact, l’effort, les priorités, les justifications et le rapport stratégique restent à intégrer.

## 13. Tests et validation

Les tests automatisés ont été exécutés. La validation manuelle finale par les membres du groupe reste à effectuer.

| Contrôles V0.5 réussis sur le poste de développement | Couverture |
|---|---|
| `test_recette.py`, `test_repository.py --api`, `test_repository.py` | Cinq jeux, RLS, versions et transactions annulées |
| `check05.py`, `check_api.py` | Sessions, permissions, entreprises distinctes, imports et suivi |
| `check_sync.py` | Panne, reprise, idempotence, conflits et persistance sur copies isolées |
| `check_ui.py` | Chrome, comptes, profil, import, exports, historique, démonstration et largeurs de 768 à 1920 px |
| `npm.cmd run build`, `npm.cmd run lint` | Compilation TypeScript, construction Vite et ESLint |

Les scripts `check*.py` nécessitent des copies de recette préparées. Lire [les instructions de test](MIGRATION05.md) avant de les lancer. Le test Chrome exige aussi Playwright et Chrome. Le client de test FastAPI émet un avertissement de dépréciation lié à httpx.

## 14. Limites actuelles

Environnement HTTP local uniquement, sans test d’intrusion indépendant. Le modèle stratégique, la réplication Neon, la restauration cloud, le périmètre client des commerciaux et l’application de bureau restent ouverts. Le lecteur CSV ne couvre que les ventes. L’interface exige un classeur complet pour importer les quatre sections. La validation manuelle du groupe reste à organiser.

## 15. Prochaines étapes

La V0.5 clôt le travail de cette phase sur les comptes, la sécurité, les données et l’interface. Le développement de nouvelles fonctions de plateforme est suspendu pendant l’intégration du modèle. L’équipe Stratégie prend en charge ISC, ST et S-STRAT. En parallèle, l’équipe base de données prépare les autorisations, la synchronisation distante et la restauration dans un environnement isolé approuvé.

Dongtao Liu coordonnera ensuite l’intégration finale, les finitions de l’interface et des rapports, les tests fonctionnels et de sécurité, le conditionnement de l’application de bureau et l’installateur Windows. La validation commune précédera la livraison V1.0.

## 16. Principes métier

Un signal n'est pas une garantie de gain — Potentiels = bornes maximales, non cumulables. La décision reste humaine.
