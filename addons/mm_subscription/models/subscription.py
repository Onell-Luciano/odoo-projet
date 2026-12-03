import logging

from dateutil.relativedelta import relativedelta
from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

_logger = logging.getLogger(__name__)

# Préfixes des numéros à Madagascar par opérateur
PREFIXES = {
    'orange': ('032', '037'),
    'mvola': ('034', '038'),
    'airtel': ('033',),
}

PRICES = {'monthly': 10000.0, 'yearly': 100000.0}


class MmSubscription(models.Model):
    _name = 'mm.subscription'
    _description = 'Abonnement Mobile Money'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'start_date desc'

    name = fields.Char(string='Référence', required=True, copy=False,
                       readonly=True, default='Nouveau')
    partner_id = fields.Many2one('res.partner', string='Client', required=True,
                                 tracking=True)
    company_id = fields.Many2one('res.company', string='Société', required=True,
                                 default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    plan = fields.Selection([
        ('monthly', 'Mensuel'),
        ('yearly', 'Annuel'),
    ], string='Formule', default='monthly', required=True, tracking=True)
    amount = fields.Monetary(string='Montant', currency_field='currency_id',
                             compute='_compute_amount', store=True)
    operator = fields.Selection([
        ('orange', 'Orange Money'),
        ('mvola', 'MVola'),
        ('airtel', 'Airtel Money'),
    ], string='Opérateur', required=True, tracking=True)
    phone = fields.Char(string='Numéro Mobile Money', required=True, tracking=True)
    start_date = fields.Date(string='Début', required=True,
                             default=fields.Date.context_today)
    end_date = fields.Date(string='Fin', compute='_compute_end_date', store=True)
    state = fields.Selection([
        ('draft', 'Brouillon'),
        ('pending', 'En attente de paiement'),
        ('paid', 'Payé'),
        ('cancelled', 'Annulé'),
    ], string='Statut', default='draft', tracking=True,
       group_expand='_expand_states')

    # Facturation
    invoice_id = fields.Many2one('account.move', string='Facture', copy=False,
                                 readonly=True)
    invoice_state = fields.Selection(related='invoice_id.payment_state',
                                     string='Paiement facture')

    # Paiement via l'API MVola
    mvola_correlation_id = fields.Char(string='ID de transaction MVola (serveur)',
                                       copy=False, readonly=True)
    mvola_transaction_ref = fields.Char(string='Référence de transaction MVola',
                                        copy=False, readonly=True, tracking=True)

    # Kanban : afficher toutes les colonnes de statut, même vides
    def _expand_states(self, states, domain):
        return [key for key, _label in self._fields['state'].selection]

    # --- Champs calculés ---
    @api.depends('plan')
    def _compute_amount(self):
        for rec in self:
            rec.amount = PRICES.get(rec.plan, 0.0)

    @api.depends('start_date', 'plan')
    def _compute_end_date(self):
        for rec in self:
            if rec.start_date:
                delta = relativedelta(months=1) if rec.plan == 'monthly' else relativedelta(years=1)
                rec.end_date = rec.start_date + delta
            else:
                rec.end_date = False

    # --- Contrainte : le numéro doit correspondre à l'opérateur ---
    @api.constrains('phone', 'operator')
    def _check_phone(self):
        for rec in self:
            phone = (rec.phone or '').replace(' ', '')
            if (len(phone) != 10 or not phone.isdigit()
                    or not phone.startswith(PREFIXES[rec.operator])):
                raise ValidationError(
                    "Le numéro %s ne correspond pas à l'opérateur choisi." % rec.phone)

    # --- Référence automatique (ABO/2026/0001) ---
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'Nouveau') == 'Nouveau':
                vals['name'] = self.env['ir.sequence'].next_by_code('mm.subscription') or 'Nouveau'
        return super().create(vals_list)

    def unlink(self):
        if any(rec.state == 'paid' for rec in self):
            raise UserError("Impossible de supprimer un abonnement payé.")
        return super().unlink()

    # --- Boutons ---
    def action_request_payment(self):
        mvola = self.env['mm.mvola.api']
        for rec in self:
            if rec.state != 'draft':
                raise UserError("Seul un abonnement en brouillon peut passer en attente de paiement.")
            if rec.operator == 'mvola' and mvola._is_configured():
                # Envoie une demande de paiement sur le téléphone du client
                rec.mvola_correlation_id = mvola._request_payment(rec)
                rec.message_post(body="Demande de paiement envoyée sur le téléphone %s via l'API MVola." % rec.phone)
            rec.state = 'pending'

    def action_confirm_payment(self):
        """Confirmation manuelle : réservée aux responsables."""
        if not self.env.user.has_group('mm_subscription.group_mm_manager'):
            raise AccessError("Seul un responsable Mobile Money peut confirmer un paiement manuellement.")
        self._mark_paid()

    def action_check_mvola_payment(self):
        """Interroge l'API MVola pour connaître le statut du paiement."""
        mvola = self.env['mm.mvola.api']
        for rec in self.filtered(lambda r: r.state == 'pending' and r.mvola_correlation_id):
            result = mvola._get_payment_status(rec.mvola_correlation_id)
            status = result.get('status')
            if status == 'completed':
                rec.mvola_transaction_ref = result.get('objectReference')
                rec._mark_paid()
            elif status == 'failed':
                rec.write({'state': 'draft', 'mvola_correlation_id': False})
                rec.message_post(body="Le paiement MVola a échoué ou a été refusé par le client.")

    def action_cancel(self):
        self.write({'state': 'cancelled'})

    def action_view_invoice(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'res_id': self.invoice_id.id,
            'view_mode': 'form',
        }

    # --- Logique métier ---
    def _mark_paid(self):
        for rec in self:
            if rec.state != 'pending':
                raise UserError("Seul un abonnement en attente de paiement peut être marqué comme payé.")
            rec.state = 'paid'
            rec._create_invoice()

    def _create_invoice(self):
        """Génère et valide la facture client de l'abonnement."""
        product = self.env.ref('mm_subscription.product_mm_subscription')
        plan_labels = dict(self._fields['plan'].selection)
        for rec in self.filtered(lambda r: not r.invoice_id):
            # sudo : la facture est générée par le système, même si l'utilisateur
            # n'a pas de droits en comptabilité
            invoice = self.env['account.move'].sudo().with_company(rec.company_id).create({
                'move_type': 'out_invoice',
                'partner_id': rec.partner_id.id,
                'invoice_origin': rec.name,
                'invoice_line_ids': [Command.create({
                    'product_id': product.id,
                    'name': "%s - Abonnement %s du %s au %s" % (
                        rec.name, plan_labels[rec.plan].lower(),
                        rec.start_date.strftime('%d/%m/%Y'), rec.end_date.strftime('%d/%m/%Y')),
                    'quantity': 1,
                    'price_unit': rec.amount,
                    'tax_ids': [Command.clear()],
                })],
            })
            invoice.action_post()
            rec.invoice_id = invoice
            rec.message_post(body="Facture %s générée." % invoice.name)

    # --- Actions planifiées ---
    @api.model
    def _cron_expire_subscriptions(self):
        expired = self.search([
            ('state', '!=', 'cancelled'),
            ('end_date', '<', fields.Date.context_today(self)),
        ])
        expired.action_cancel()
        expired.message_post(body="Abonnement expiré : annulé automatiquement.")

    @api.model
    def _cron_check_mvola_payments(self):
        pending = self.search([('state', '=', 'pending'), ('mvola_correlation_id', '!=', False)])
        for rec in pending:
            try:
                rec.action_check_mvola_payment()
                self.env.cr.commit()
            except Exception:
                self.env.cr.rollback()
                _logger.exception("Vérification MVola impossible pour %s", rec.name)
