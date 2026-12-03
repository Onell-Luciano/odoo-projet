"""Client de l'API MVola Merchant Pay (Telma Madagascar).

Documentation : https://www.mvola.mg/devportal
Flux : 1) jeton OAuth2  2) demande de paiement  3) suivi du statut.
"""
import base64
import re
import uuid
from datetime import datetime, timezone

import requests

from odoo import api, models
from odoo.exceptions import UserError

SANDBOX_URL = 'https://devapi.mvola.mg'
PRODUCTION_URL = 'https://api.mvola.mg'
MERCHANT_PAY_PATH = '/mvola/mm/transactions/type/merchantpay/1.0.0/'
TIMEOUT = 30


class MvolaApi(models.AbstractModel):
    _name = 'mm.mvola.api'
    _description = 'Client API MVola'

    @api.model
    def _get_config(self):
        icp = self.env['ir.config_parameter'].sudo()
        get = lambda key: icp.get_param('mm_subscription.mvola_' + key) or ''
        return {
            'base_url': SANDBOX_URL if get('sandbox') else PRODUCTION_URL,
            'consumer_key': get('consumer_key'),
            'consumer_secret': get('consumer_secret'),
            'merchant_number': get('merchant_number').replace(' ', ''),
            'partner_name': get('partner_name') or self.env.company.name,
        }

    @api.model
    def _is_configured(self):
        config = self._get_config()
        return all(config[k] for k in ('consumer_key', 'consumer_secret', 'merchant_number'))

    @api.model
    def _get_token(self, config):
        credentials = base64.b64encode(
            ('%s:%s' % (config['consumer_key'], config['consumer_secret'])).encode()).decode()
        response = self._call('post', config['base_url'] + '/token', headers={
            'Authorization': 'Basic ' + credentials,
            'Content-Type': 'application/x-www-form-urlencoded',
            'Cache-Control': 'no-cache',
        }, data={'grant_type': 'client_credentials', 'scope': 'EXT_INT_MVOLA_SCOPE'})
        return response['access_token']

    @api.model
    def _headers(self, config):
        return {
            'Authorization': 'Bearer ' + self._get_token(config),
            'Version': '1.0',
            'X-CorrelationID': str(uuid.uuid4()),
            'UserLanguage': 'FR',
            'UserAccountIdentifier': 'msisdn;' + config['merchant_number'],
            'partnerName': config['partner_name'],
            'Content-Type': 'application/json',
            'Cache-Control': 'no-cache',
        }

    @api.model
    def _request_payment(self, subscription):
        """Envoie la demande de paiement ; renvoie le serverCorrelationId."""
        config = self._get_config()
        reference = re.sub(r'[^A-Za-z0-9-]', '-', subscription.name)
        body = {
            'amount': str(int(subscription.amount)),
            'currency': 'Ar',
            # MVola refuse les caractères spéciaux et limite à 50 caractères
            'descriptionText': re.sub(r'[^A-Za-z0-9 ]', ' ', 'Abonnement ' + reference)[:50],
            'requestDate': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z'),
            'requestingOrganisationTransactionReference': reference,
            'originalTransactionReference': reference,
            'debitParty': [{'key': 'msisdn', 'value': subscription.phone.replace(' ', '')}],
            'creditParty': [{'key': 'msisdn', 'value': config['merchant_number']}],
            'metadata': [
                {'key': 'partnerName', 'value': config['partner_name']},
                {'key': 'fc', 'value': 'USD'},
                {'key': 'amountFc', 'value': '1'},
            ],
        }
        response = self._call('post', config['base_url'] + MERCHANT_PAY_PATH,
                              headers=self._headers(config), json=body)
        return response['serverCorrelationId']

    @api.model
    def _get_payment_status(self, correlation_id):
        """Renvoie le statut : pending, completed ou failed."""
        config = self._get_config()
        return self._call('get', config['base_url'] + MERCHANT_PAY_PATH + 'status/' + correlation_id,
                          headers=self._headers(config))

    @api.model
    def _call(self, method, url, **kwargs):
        try:
            response = getattr(requests, method)(url, timeout=TIMEOUT, **kwargs)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise UserError("Erreur lors de l'appel à l'API MVola : %s" % e) from e
