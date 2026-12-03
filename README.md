# Abonnements Mobile Money — module Odoo 18

Module Odoo qui gère des abonnements payés par Mobile Money à Madagascar
(Orange Money, MVola, Airtel Money).

## Fonctionnalités
- Référence automatique `ABO/AAAA/0001` (`ir.sequence` + surcharge de `create`)
- Formule mensuelle (10 000 Ar) ou annuelle (100 000 Ar), montant et date de fin calculés (`@api.depends`)
- Contrôle du numéro selon l'opérateur (`@api.constrains`) :
  Orange 032/037, MVola 034/038, Airtel 033
- Cycle de vie : Brouillon → En attente de paiement → Payé (ou Annulé), via des boutons
- Vues kanban (colonnes par statut), liste (couleurs, total) et formulaire avec barre de statut
- Chatter : historique des modifications et activités (`mail.thread`, `tracking=True`)
- Héritage de `res.partner` (`_inherit` + `xpath`) : bouton intelligent et onglet des abonnements sur la fiche client
- Action planifiée (`ir.cron`) quotidienne qui annule les abonnements expirés

## Lancer en local
Le module se trouve dans `addons/mm_subscription`. Pour le lancer :
```bash
docker compose up -d
```
Ouvrir http://localhost:8069, créer une base, activer le mode développeur,
mettre à jour la liste des applications puis installer « Abonnements Mobile Money ».
