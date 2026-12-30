# Contrat d’intégration de la stratégie commerciale — proposition

**À valider par le groupe et les enseignants.** Cette note décrit une piste d’intégration. La V0.5 ne fournit ni modèle stratégique opérationnel ni route de calcul. Les exemples affichés en démonstration ne sont pas des recommandations calculées.

## 1. Entrées du modèle Python

Partir du numéro `analysis_id` d’une analyse Commerce terminée, de portée `FILE`. Le serveur établit le tenant et l’acteur depuis la session et contrôle l’accès au rapport. Charger le manifeste `input_manifest`, le lot, la séquence de publication, les paramètres, la version du moteur, le DQ, les exclusions, les signaux SR et les cas non analysables. Utiliser les versions de produits, clients, tarifs et lignes de factures désignées par l’instantané. Ne pas substituer les dernières valeurs disponibles à ces références historiques.

Le profil courant fournit nom, secteur, chiffre d’affaires et effectif. Le groupe doit fixer la date de référence, le traitement des valeurs absentes et la stratégie de conservation des profils historiques. La V0.5 ne calcule pas la catégorie de taille.

## 2. Résultats à définir

| Ensemble | Questions à trancher |
|---|---|
| ISC et déclencheurs ST | Identifiants, unités, seuils, statut et motifs de non-analyse |
| Recommandations S-STRAT | Conditions d’application, justification, sources et liens vers les signaux |
| Impact, effort et priorité | Échelles, hypothèses, comparabilité et règles validées par les enseignants |
| Reproductibilité | Version du modèle, paramètres, versions des données et référence Commerce |
| Rapport | Structure, traçabilité des preuves et validation humaine |

## 3. Chemin d’intégration proposé

1. Isoler le calcul Python dans un module dédié avec des tests sur les cinq classeurs. Préserver SR001 à SR016. Vérifier les résultats attendus avec les responsables métier.
2. Préparer un adaptateur serveur dans FastAPI. Contrôler les droits de lecture et de calcul, refuser une référence hors tenant et transmettre uniquement les entrées vérifiées. Définir ensemble le contrat HTTP avant d’ajouter une route.
3. Examiner `probita_commerce/repository.py` et les contraintes de `database/tables.sql`. La méthode existante `Repository.save_strategies(analysis_id, version=…, indicators=…, signals=…, strategies=…, focus=…)` publie les résultats d’un calcul externe. Vérifier la correspondance avec `indicators`, `signals` et `strategies`, la transaction et les références aux lignes sources. Relire le résultat avec `get_strategies` en utilisant l’identifiant de l’analyse STRATEGIE publiée. Ne pas fabriquer de valeurs pour compléter une colonne.
4. Définir les types TypeScript, puis brancher un service de lecture sur les pages ISC, recommandations, plan d’action et rapports. Afficher clairement les absences de données et les motifs. Garder les exemples statiques séparés.
5. Tester deux entreprises, une ancienne analyse après correction, un calcul impossible, une erreur avant validation et une répétition du même calcul. Pour une future réplication, attendre l’accusé du rapport Commerce et reconstruire les références sur la cible. Aucun événement stratégique n’est envoyé en V0.5.

Un signal n'est pas une garantie de gain — Potentiels = bornes maximales, non cumulables. La décision reste humaine.
