# Serveur PROBITA V0.5 et moteur Commerce V2

Le service FastAPI relie le moteur Python au stockage PostgreSQL. Les coûts proviennent du référentiel produits. Le module Procurement ne constitue pas une dépendance d’exécution.

## Installation

Suivre le [guide principal](README.md) pour les deux instances, la configuration, les migrations et le premier compte. Les commandes suivantes supposent les dépendances installées et un terminal à la racine du dépôt.

```powershell
.\.venv\Scripts\python.exe test_recette.py
.\.venv\Scripts\python.exe main.py jeux_test\jeu_1_modele.xlsx
.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000
```

Les deux premières commandes servent à vérifier le moteur seul. Le parcours connecté passe par l’API. Pour les exports du programme en ligne de commande, ajouter `--out exports` après le fichier.

## Documents du serveur

- [Contrat HTTP](API.md) et [authentification](AUTH.md)
- [Schéma métier](README_DB.md), [migration et tests](MIGRATION05.md) et [synchronisation](SYNC.md)
- [Contrat Stratégie à confirmer](STRATEGY_INTEGRATION.md)

## Format d'entrée

Un classeur `.xlsx` avec **tout sur un seul onglet**, sections empilées :
1. « Référentiel produits (coûts issus du module Procurement) »
2. « Référentiel clients (pseudonymisés) »
3. « Grille tarifaire contractuelle »
4. « Lignes de factures de vente »

Le module lit le premier onglet et découpe les sections par leur libellé.

## Règles implémentées

SR001 dispersion prix, SR002 inter-segments, SR003 dérive client,
SR004 baisse anormale PV, SR005 baisse volume, SR006 remise hors seuil,
SR007 hors grille, SR008 dérive remises, SR009 dérogation récurrente,
SR010 vente sous coût, SR011 coût non répercuté (fenêtres 6+6 m),
SR012 érosion marge, SR013 client marge négative, SR014 concentration CA,
SR015 décroissance, SR016 écart grille. SR018 reste différée.

Contrôles d'entrée : R-ENT-1 (colonnes obligatoires `customer_id` et
`unit_price_net` sinon rejet total), R-ENT-2 (lignes invalides exclues et
comptées), R-ENT-3 (doublons ignorés et journalisés), R-REM-1 (remise
inconnue = « Non analysable »), R-PREP-1 (SKU hors référentiel signalé),
R-PREP-2 (segment « Tous », jamais inventé).

## Doctrine (respectée par le code)

- Un signal n'est pas une garantie de gain.
- Les potentiels sont des BORNES MAX, jamais cumulées entre règles.
- Aucune valeur n'est inventée ; donnée manquante => « Non analysable ».
- Montants, pourcentages et confiance sont toujours séparés.
- Calcul 100 % déterministe ; l'humain décide.

## Sorties

- Console : DQ, confiance globale, exclusions, signaux (règle, périmètre,
  borne max en EUR, confiance, détail), synthèse par règle.
- CSV (`--out`) : `*_signaux.csv` et `*_rapport_qualite.csv`.

## Structure

```
probita_commerce/
  model.py      structures (SaleLine, Product, Client, GridEntry, ImportReport)
  importer.py   lecture du classeur, CSV limité aux ventes
  quality.py    contrôle qualité, DQ, exclusions
  rules.py      moteurs SR001-SR016 (+ paramètres P)
  engine.py     orchestration
  report.py    console + CSV
main.py         point d'entrée CLI
test_recette.py recette sur les 5 jeux
requirements.txt
```
