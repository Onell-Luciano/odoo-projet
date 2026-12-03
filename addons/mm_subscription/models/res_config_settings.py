from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    mm_mvola_sandbox = fields.Boolean(
        string='Environnement de test MVola', default=True,
        config_parameter='mm_subscription.mvola_sandbox')
    mm_mvola_consumer_key = fields.Char(
        string='Consumer Key', config_parameter='mm_subscription.mvola_consumer_key')
    mm_mvola_consumer_secret = fields.Char(
        string='Consumer Secret', config_parameter='mm_subscription.mvola_consumer_secret')
    mm_mvola_merchant_number = fields.Char(
        string='Numéro marchand', config_parameter='mm_subscription.mvola_merchant_number')
    mm_mvola_partner_name = fields.Char(
        string='Nom du partenaire', config_parameter='mm_subscription.mvola_partner_name')
