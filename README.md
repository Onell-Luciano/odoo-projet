# Abonnements Mobile Money — module Odoo 18

Module Odoo qui gère des abonnements payés par Mobile Money à Madagascar
(Orange Money, MVola, Airtel Money), de la demande de paiement jusqu'à la facture.

## Fonctionnalités
- **Abonnements** : référence automatique `ABO/AAAA/0001` (`ir.sequence` + surcharge de `create`),
  formule mensuelle (10 000 Ar) ou annuelle (100 000 Ar), montant et date de fin calculés (`@api.depends`)
- **Contrôle du numéro** selon l'opérateur (`@api.constrains`) : Orange 032/037, MVola 034/038, Airtel 033
- **Cycle de vie** : Brouillon → En attente de paiement → Payé (ou Annulé)
- **Facturation** : une facture client est générée et validée automatiquement au paiement (module `account`)
- **Paiement MVola par API** : demande de paiement envoyée sur le téléphone du client, puis suivi
  du statut (bouton ou action planifiée toutes les 5 minutes). Sans identifiants, la confirmation se fait à la main
- **Reçu PDF** (rapport QWeb)
- **Sécurité** : groupes Utilisateur / Responsable (seul le responsable confirme un paiement à la main
  et supprime un abonnement), règle multi-société
- **Vues** : kanban par statut, liste, formulaire avec barre de statut, chatter (historique des modifications)
- **Héritage de `res.partner`** (`_inherit` + `xpath`) : bouton intelligent et onglet des abonnements sur la fiche client
- **Actions planifiées** (`ir.cron`) : annulation des abonnements expirés, vérification des paiements MVola
- **Tests automatisés** : 15 tests (calculs, contraintes, facture, droits d'accès, cron, rapport, API MVola simulée)

## Lancer en local
Le module se trouve dans `addons/mm_subscription`. Pour le lancer :
```bash
docker compose up -d
```
Ouvrir http://localhost:8069, créer une base, activer le mode développeur,
mettre à jour la liste des applications puis installer « Abonnements Mobile Money ».

## Lancer les tests
```bash
docker compose run --rm odoo odoo -d <base> -u mm_subscription --test-enable \
  --test-tags /mm_subscription --stop-after-init --no-http \
  --db_host=db --db_user=odoo --db_password=odoo
```

## Configurer l'API MVola
1. Créer une application sur le portail développeur MVola pour obtenir une *Consumer Key* et un *Consumer Secret*.
2. Dans Odoo : Mobile Money → Configuration → Paramètres, saisir les identifiants et le numéro marchand,
   en laissant « Environnement de test » coché.
3. Créer un abonnement MVola et cliquer sur « Demander le paiement ».
