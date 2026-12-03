from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    mm_subscription_ids = fields.One2many(
        'mm.subscription', 'partner_id', string='Abonnements Mobile Money')
    mm_subscription_count = fields.Integer(
        string="Nombre d'abonnements", compute='_compute_mm_subscription_count')

    def _compute_mm_subscription_count(self):
        for partner in self:
            partner.mm_subscription_count = len(partner.mm_subscription_ids)

    def action_view_mm_subscriptions(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Abonnements',
            'res_model': 'mm.subscription',
            'view_mode': 'list,form',
            'domain': [('partner_id', '=', self.id)],
            'context': {'default_partner_id': self.id},
        }
