from dateutil.relativedelta import relativedelta
from odoo import api, fields, models
from odoo.exceptions import ValidationError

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
    _order = 'start_date desc'

    name = fields.Char(string='Référence', required=True, copy=False,
                       readonly=True, default='Nouveau')
    partner_id = fields.Many2one('res.partner', string='Client', required=True)
    plan = fields.Selection([
        ('monthly', 'Mensuel'),
        ('yearly', 'Annuel'),
    ], string='Formule', default='monthly', required=True)
    amount = fields.Float(string='Montant (Ar)',
                          compute='_compute_amount', store=True)
    operator = fields.Selection([
        ('orange', 'Orange Money'),
        ('mvola', 'MVola'),
        ('airtel', 'Airtel Money'),
    ], string='Opérateur', required=True)
    phone = fields.Char(string='Numéro Mobile Money', required=True)
    start_date = fields.Date(string='Début', required=True,
                             default=fields.Date.context_today)
    end_date = fields.Date(string='Fin', compute='_compute_end_date', store=True)
    state = fields.Selection([
        ('draft', 'Brouillon'),
        ('pending', 'En attente de paiement'),
        ('paid', 'Payé'),
        ('cancelled', 'Annulé'),
    ], string='Statut', default='draft')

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

    # --- Boutons ---
    def action_request_payment(self):
        self.write({'state': 'pending'})

    def action_confirm_payment(self):
        self.write({'state': 'paid'})

    def action_cancel(self):
        self.write({'state': 'cancelled'})
