# Authentification et contrôle des accès — V0.5

## Premier accès

Après la [migration](MIGRATION05.md), ouvrir PowerShell à la racine du dépôt sur le poste de développement privé. La base source doit être active.

```powershell
.\.venv\Scripts\python.exe identity.py
```

Saisir une nouvelle adresse fictive, un nom puis deux fois un mot de passe unique de 12 à 128 caractères. La saisie du secret est masquée. Relever le numéro d’entreprise affiché. Le programme utilise l’entreprise de recette locale déjà créée par le script SQL. Il refuse un deuxième administrateur initial actif V0.5. Les comptes techniques et les comptes de démonstration du jeu initial ne sont pas utilisables pour se connecter.

Dans **Gestion des utilisateurs**, un administrateur crée les autres comptes de son entreprise. Il peut rechercher un compte, modifier son nom, son adresse et son rôle, le désactiver ou remplacer son mot de passe. Laisser le champ de réinitialisation vide pour le conserver. Communiquer tout secret temporaire par un canal privé et demander un changement immédiat dans **Profil entreprise**. Aucun changement forcé ni service de récupération autonome n’est disponible. Conserver un second administrateur de confiance si nécessaire.

La gestion des utilisateurs interdit la modification de son propre compte. Un verrou sérialise les modifications et le serveur revérifie l’administrateur après acquisition du verrou. Une modification du compte révoque ses sessions. La désactivation conserve les rapports, les avis et les traces d’audit.

## Matrice effective

| Capacité | ADMIN_CLIENT | HABILITE_MARGES | STANDARD | ADMIN_PLATEFORME |
|---|---|---|---|---|
| Consulter le profil, changer son mot de passe | Oui | Oui | Oui | Aucun accès entreprise |
| Modifier le profil, gérer les comptes, lire /audit | Oui | Non | Non | Non |
| Importer et lancer l’analyse | Oui | Si `can_import` | Non | Non |
| Rapports complets, historique, opportunités, suivi et export | Oui | Oui | Non | Non |
| État et historique de synchronisation | Oui | Oui | Non | Non |
| Lancer ou relancer une synchronisation | Entreprise source configurée uniquement | Non | Non | Non |

Le serveur conserve les restrictions de `Repository._permit`. Le rôle plateforme n’a pas de tenant. Les affectations `sales_assignments` identifient un client, un mois et un représentant sous forme de texte. Il manque un lien fiable avec `users`. Le groupe doit définir les règles de correspondance et les périodes d’accès avant toute ouverture des rapports aux commerciaux.

## Cycle de session

Le numéro saisi à la connexion sélectionne la partition RLS. Le serveur vérifie l’entreprise, l’adresse, le compte actif et le mot de passe. scrypt utilise N=131072, r=8, p=1, un sel aléatoire de 16 octets et une sortie de 32 octets. Un processus accepte dix tentatives de connexion par minute au total, succès compris.

Le cookie HttpOnly et SameSite Strict contient un sélecteur d’entreprise et un secret aléatoire de 32 octets. La base conserve uniquement son empreinte SHA-256. Expiration fixe après huit heures. La déconnexion révoque la session courante. Un changement de mot de passe révoque toutes les sessions du compte. Au rechargement, React appelle `GET /auth/me`. Le navigateur conserve seulement des préférences de démonstration et le numéro du dernier rapport. Un contrôle facultatif `X-Account` détecte un changement de compte entre onglets.

Chaque appel métier vérifie la session puis rétablit les paramètres transactionnels `app.tenant_id` et `app.user_id` sur une connexion dédiée, sans pool. Le rôle SQL `probita_backend` reste soumis à la RLS. Les requêtes POST exigent une origine autorisée et l’en-tête `X-Probita`. Les actions sur les utilisateurs, les profils et les suivis sont journalisées. Les boutons CSV et PDF relisent le rapport réel. Les copies déjà téléchargées ne sont pas révocables.

## Limites de sécurité

HTTP de développement sur 127.0.0.1 uniquement. Le cookie n’a pas l’attribut Secure. Les cookies peuvent être transmis aux autres services HTTP du même hôte. Éviter les services non fiables. Protéger les configurations locales et les sauvegardes. Le rôle technique partagé dispose des droits de gestion des comptes et de lecture des empreintes dans la partition active. Avant une exploitation partagée, prévoir HTTPS, cookies Secure, séparation des comptes techniques, limitation distribuée, procédure de récupération et audit indépendant. Aucun test d’intrusion indépendant n’a été réalisé.
