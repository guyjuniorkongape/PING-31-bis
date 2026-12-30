# PROBITA Commerce V0.5 — Windows local

Données synthétiques uniquement, accès par 127.0.0.1. Après V0.4 appliquer [la migration](MIGRATION05.md)
et créer le premier administrateur selon [AUTH.md](AUTH.md). Ne jamais exposer ce serveur sur le réseau.
Tous les chemins sauf /health, /health/local, /health/db, /health/cloud et POST /auth/login exigent une session.
Utiliser credentials include, Origin http://127.0.0.1:5173 ou http://127.0.0.1:8000 et X-Probita égal à 1 pour chaque POST.
X-Account facultatif doit correspondre au compte de la session. HTTP 401 session absente ou expirée, 403 accès refusé, 429 limite atteinte.

| Méthode | Route | Corps ou réponse |
|---|---|---|
| POST | /auth/login | tenant numérique, email, password. Cookie HttpOnly, SameSite Strict, 8 h |
| GET | /auth/me | id, tenant_id, name, email, company, role, is_active, can_import, admin, full, upload |
| POST | /auth/logout | révoque la session courante |
| POST | /auth/change-password | current, password. Révoque toutes les sessions du compte |
| GET / POST | /profile | name, sector, employee_count, annual_revenue. Seul le nom est obligatoire en lecture. En écriture, fournir les quatre clés et utiliser null pour les valeurs facultatives absentes. Modification administrateur |
| GET / POST | /users | administrateur. name, email, role, is_active, can_import, password requis à la création. Fournir id pour modifier, mot de passe vide pour le conserver |
| GET | /audit | administrateur, 100 dernières opérations du tenant |

Les identifiants transmis à /users désignent le compte géré. Les droits proviennent de la session.
Historique avec q (fichier ou numéro), start et end inclus au format AAAA-MM-JJ, dq minimal, state,
asc et page à partir de 1. Dix lots par page et une ligne supplémentaire éventuelle pour activer Suivant.
Une répétition identique reconnue renvoie unchanged=true. Historique de synchronisation avec current_state pour chaque événement.

## Démarrage

Suivre les sections 9 et 10 du [guide principal](README.md). Après création des deux instances locales et de l’administrateur, lancer depuis la racine du dépôt sur un seul processus.

```powershell
.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000
```

La configuration générée utilise DB_MODE=local, POSTGRES_DB=probita, POSTGRES_HOST=127.0.0.1 et POSTGRES_PORT=55432. Le serveur emploie probita_api puis SET LOCAL ROLE probita_backend. Les paramètres du compte d’administration PostgreSQL servent au provisionnement et à certains tests. Aucune valeur secrète ne doit être transmise à React.

## Contrat HTTP

Base http://127.0.0.1:8000. Documentation interactive désactivée.

| Méthode | Chemin | Résultat |
|---|---|---|
| GET | /health | Processus actif |
| GET | /health/db | Disponibilité locale |
| POST | /commerce/analyses | multipart file .xlsx, 15 Mio, FULL, source LOCAL_XLSX |
| GET | /commerce/analyses | Lots paginés hors seed, analysis_id nullable |
| GET | /commerce/analyses/{aid} | Rapport Commerce complet avec suivi |
| GET | /commerce/analyses/{aid}/opportunites/{sid} | Signal SR analysable par identifiant SQL |
| POST | /commerce/analyses/{aid}/opportunites/{sid} | Suivi JSON, retourne le rapport actualisé |

Le succès renvoie directement CommerceReport (Interface/src/types/commerce.ts),
avec analysis_id et id de signal en chaînes. Rejet métier HTTP 200 avec
rejet=true, motifs, dq=null et signaux vide. Sans période, seul un audit
est créé. HTTP 409 demande une confirmation avant de renvoyer le même fichier
avec approve_changes=true. Aucune correction automatique. HTTP 413/415/422
pour taille, format ou données invalides, 403 droits, 404 introuvable,
503 connexion/configuration et 500 erreur interne. Le détail technique reste privé.

Exemple de suivi `{"statut":"En cours","avis":"Pertinent"}`.
Statuts locaux À traiter, En cours, Traitée, Écartée. Avis facultatif
Pertinent ou Peu pertinent dans status_history.comment. Le dernier avis
non vide reste visible. Historique par tenant, COMMERCE et business_key,
commun aux analyses de même clé, y compris les jeux synthétiques différents.
Ces libellés restent à valider avec le groupe.

## Vérification

Depuis Backend utiliser .\.venv\Scripts\python.exe avec test_recette.py,
test_repository.py --api, test_repository.py (transaction annulée),
puis check_api.py. Ce dernier publie les jeux et confirme les corrections
dans la base de test. Pour check_ui.py, installer playwright dans le venv,
disposer de Chrome, construire Interface et libérer 5173 et 8000.
Le test lance des serveurs temporaires et conserve les versions et avis de test.

## Intégration future

Avant un déploiement partagé, revoir la politique de sécurité et les rôles techniques. Le futur service Stratégie pourra
recevoir un analysis_id Commerce, calculer côté serveur sur son manifeste,
puis appeler Repository.save_strategies et get_strategies. Aucune route
de calcul stratégique exposée en V0.5.

## Synchronisation du socle V0.4

Les routes suivantes sont à la racine du serveur HTTP. Le frontend utilise
http://127.0.0.1:8000. Le tenant métier vient de la session.

| Requête | Réponse |
|---|---|
| GET /health/local | Alias de /health/db, ok=true ou HTTP 403/503/500 |
| GET /health/cloud | mode mock ou off, ok=true/false/null (désactivé), indépendant de la base locale |
| GET /sync/status | État local, mode, running, pending, failed, conflicts, synced, last_success, last_error et reports par analysis_id |
| GET /sync/history | 100 dernières tentatives du tenant, analyse, type de tâche, heure, état et motif filtré |
| POST /sync/run | Cycle immédiat de 25 tâches au maximum, nombre processed, 409 si désactivé |
| POST /sync/run?retry=true | Reprise immédiate si un échec existe, dans l'ordre des dépendances |

Chaque reports[id] contient local_saved, cloud_saved, last_success et state.
local indique une analyse hors file, pending une attente, failed une tentative
non confirmée, conflict un arrêt pour divergence, synced une confirmation.
cloud_saved porte sur le rapport. Un suivi ultérieur peut être en attente
même lorsque le rapport est confirmé. Les compteurs portent sur les tâches,
pas les lignes de factures. last_error désigne le dernier incident historique,
même après reprise. Une réponse processed=0 n'atteste pas du succès.
Contrôler /sync/status et /sync/history. Les heures sont ISO 8601 avec fuseau.

La mise à jour automatique nécessite un processus FastAPI actif. Le frontend
actualise les états toutes les 12 secondes. Le traitement en cours est un
indicateur du processus courant. Déployer un seul processus en développement.

Pour les tests V0.5 suivre [le protocole sur copies isolées](MIGRATION05.md). Ne jamais exécuter les tests sur Neon.
