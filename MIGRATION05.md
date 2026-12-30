# Migration locale et recette isolée — V0.5

## Périmètre

La migration concerne uniquement la source PostgreSQL de développement `probita` sur 127.0.0.1:55432. Elle exige le socle V0.4 avec `sync_outbox`. La cible de simulation sur 55433 conserve son schéma de reçus. Ne rien appliquer à Neon.

Pour une installation vide, suivre les étapes 9 et 10 du [guide principal](README.md). Pour une source V0.4 existante, ne relancer aucun `init`. Suspendre les imports, attendre la fin de la file, arrêter FastAPI et préparer une sauvegarde cohérente des deux instances.

## Sauvegarde physique et vérification

Commandes PowerShell depuis la racine du dépôt, avec PostgreSQL 16 x64 installé par le guide. Les répertoires de sauvegarde et de test doivent être nouveaux. Arrêter si un nom existe déjà ou si une commande échoue. Garder les secrets locaux associés aux deux instances en lieu sûr. Les sauvegardes contiennent des données sensibles.

```powershell
$pg = '.\.local\node_modules\@embedded-postgres\windows-x64\native\bin\pg_ctl.exe'
if ((Test-Path .local\copie05) -or (Test-Path .local\verify05) -or (Test-Path .local\mock05)) { throw 'Répertoire déjà présent' }
.\.venv\Scripts\python.exe local_db.py stop
.\.venv\Scripts\python.exe sandbox_db.py stop
if ((Test-Path .local\probita\postmaster.pid) -or (Test-Path .local\mock\postmaster.pid)) { throw 'Instance encore active' }
New-Item -ItemType Directory .local\copie05
Copy-Item .local\probita .local\copie05\source -Recurse -ErrorAction Stop
Copy-Item .local\mock .local\copie05\cible -Recurse -ErrorAction Stop
Copy-Item .local\copie05\source .local\verify05 -Recurse -ErrorAction Stop
Copy-Item .local\copie05\cible .local\mock05 -Recurse -ErrorAction Stop
.\.venv\Scripts\python.exe local_db.py start
.\.venv\Scripts\python.exe sandbox_db.py start
& $pg -D .local\verify05 -o '-p 55435' -l .local\verify05.log -w start
& $pg -D .local\mock05 -o '-p 55436' -l .local\mock05.log -w start
```

Conserver la copie froide intacte. Tester uniquement sur les deux duplicatas. Ne jamais démarrer une API ordinaire sur la copie source avec la cible habituelle. Comparer les rapports, les événements et les reçus avant et après migration.

## Application et retour arrière

```powershell
.\.venv\Scripts\python.exe -c "from migrate05 import migrate; print(migrate(55435))"
.\.venv\Scripts\python.exe migrate05.py up
```

La première ligne cible le duplicata, la seconde la source habituelle. Le programme contrôle le chemin du cluster et le marqueur de version, puis sérialise la migration sous verrou transactionnel. Le SQL crée `local_sessions`, sa clé étrangère composite et sa politique RLS forcée. Il accorde au rôle technique la lecture des empreintes, la gestion des colonnes utilisateur nécessaires, la modification de quatre champs du profil et la lecture du journal. Un nouvel appel détecte la version déjà présente. Exécuter uniquement via le programme. Créer ensuite le premier administrateur selon [AUTH.md](AUTH.md).

En cas de retour arrière planifié, arrêter l’API, refaire une sauvegarde et vérifier les dépendances. `.\.venv\Scripts\python.exe migrate05.py down` supprime les sessions et retire les droits ajoutés. Les comptes, empreintes, profils et historiques métier demeurent. Pour répéter l’essai sur le duplicata, utiliser `migrate(55435, True)` puis `migrate(55435)`. Ne jamais écraser une base plus récente avec la copie froide. Restaurer à côté et contrôler les changements survenus depuis la sauvegarde. La version antérieure de l’API ne protège pas les accès par session.

## Recette sur données synthétiques

Depuis la racine du dépôt, lancer séparément les contrôles suivants. `test_recette.py` est autonome. `test_repository.py --api` vérifie la connexion en lecture seule. `test_repository.py` utilise une transaction annulée sur la base de développement. Les quatre scripts `check` conservent leurs données fictives sur les copies 55435 et 55436. Utiliser uniquement des copies issues de la même installation de recette, avec les fichiers Excel originaux et leurs versions de moteur compatibles.

```powershell
.\.venv\Scripts\python.exe test_recette.py
.\.venv\Scripts\python.exe test_repository.py --api
.\.venv\Scripts\python.exe test_repository.py
.\.venv\Scripts\python.exe check_api.py
.\.venv\Scripts\python.exe check05.py
.\.venv\Scripts\python.exe check_sync.py
.\.venv\Scripts\python.exe -m pip install playwright
.\.venv\Scripts\python.exe check_api.py
.\.venv\Scripts\python.exe check_api.py
.\.venv\Scripts\python.exe check_ui.py
```

Sur des copies vierges, lancer d’abord check_api.py pour obtenir au moins un rapport lisible par check05.py. Les deux passages supplémentaires de check_api.py créent assez de lots pour que le bouton « Suivant » de la recette Chrome soit actif (plus de dix lots). On peut les omettre si la copie possède déjà deux pages. Le compte et les lots de ces scripts sont réservés au tenant de recette nº 1. Ne pas utiliser cette procédure sur des données réelles.

Le scénario de synchronisation arrête et redémarre les deux copies et simule des interruptions de processus. Le test Chrome exige Google Chrome installé, une construction préalable de l’interface et les ports 8000 et 5173 libres. Les tests ne doivent pas tourner en parallèle. Après la recette, arrêter les copies depuis la même console.

```powershell
& $pg -D .local\verify05 -w stop
& $pg -D .local\mock05 -w stop
```

Lors du développement, le cycle application, répétition, annulation et réapplication a été vérifié sur copie. Après migration de la source V0.4, les 13 rapports historiques étaient lisibles et les 28 événements confirmés correspondaient aux 28 reçus. Ces nombres décrivent le poste de développement et ne sont pas attendus sur une installation vierge.
