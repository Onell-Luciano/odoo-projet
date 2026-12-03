from unittest.mock import MagicMock, patch

from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import MmSubscriptionCommon

REQUESTS = 'odoo.addons.mm_subscription.models.mvola_api.requests'


def fake_response(payload):
    response = MagicMock()
    response.json.return_value = payload
    return response


@tagged('post_install', '-at_install')
class TestMvola(MmSubscriptionCommon):
    """L'API MVola est simulée (mock) : aucun appel réseau pendant les tests."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        icp = cls.env['ir.config_parameter'].sudo()
        icp.set_param('mm_subscription.mvola_sandbox', 'True')
        icp.set_param('mm_subscription.mvola_consumer_key', 'key')
        icp.set_param('mm_subscription.mvola_consumer_secret', 'secret')
        icp.set_param('mm_subscription.mvola_merchant_number', '0343500004')

    def _mvola_subscription(self):
        return self._create_subscription(operator='mvola', phone='034 35 000 03')

    def test_request_payment_calls_api(self):
        sub = self._mvola_subscription()
        token = fake_response({'access_token': 'TOKEN'})
        initiate = fake_response({'status': 'pending', 'serverCorrelationId': 'CORR-1'})
        with patch(REQUESTS) as requests_mock:
            requests_mock.post.side_effect = [token, initiate]
            sub.action_request_payment()

        self.assertEqual(sub.state, 'pending')
        self.assertEqual(sub.mvola_correlation_id, 'CORR-1')
        url, kwargs = requests_mock.post.call_args.args[0], requests_mock.post.call_args.kwargs
        self.assertTrue(url.startswith('https://devapi.mvola.mg/mvola/mm/transactions/type/merchantpay'))
        self.assertEqual(kwargs['headers']['Authorization'], 'Bearer TOKEN')
        self.assertEqual(kwargs['headers']['UserAccountIdentifier'], 'msisdn;0343500004')
        body = kwargs['json']
        self.assertEqual(body['amount'], '10000')
        self.assertEqual(body['debitParty'], [{'key': 'msisdn', 'value': '0343500003'}])
        self.assertNotIn('/', body['descriptionText'])

    def test_completed_payment_marks_paid_and_invoices(self):
        sub = self._mvola_subscription()
        sub.write({'state': 'pending', 'mvola_correlation_id': 'CORR-1'})
        with patch(REQUESTS) as requests_mock:
            requests_mock.post.return_value = fake_response({'access_token': 'TOKEN'})
            requests_mock.get.return_value = fake_response(
                {'status': 'completed', 'objectReference': 'TX-42'})
            sub.action_check_mvola_payment()

        self.assertEqual(sub.state, 'paid')
        self.assertEqual(sub.mvola_transaction_ref, 'TX-42')
        self.assertEqual(sub.invoice_id.state, 'posted')
        self.assertTrue(requests_mock.get.call_args.args[0].endswith('/status/CORR-1'))

    def test_failed_payment_goes_back_to_draft(self):
        sub = self._mvola_subscription()
        sub.write({'state': 'pending', 'mvola_correlation_id': 'CORR-1'})
        with patch(REQUESTS) as requests_mock:
            requests_mock.post.return_value = fake_response({'access_token': 'TOKEN'})
            requests_mock.get.return_value = fake_response({'status': 'failed'})
            sub.action_check_mvola_payment()
        self.assertEqual(sub.state, 'draft')
        self.assertFalse(sub.mvola_correlation_id)
        self.assertFalse(sub.invoice_id)

    def test_network_error_is_reported(self):
        import requests
        sub = self._mvola_subscription()
        with patch(REQUESTS) as requests_mock:
            requests_mock.exceptions = requests.exceptions
            requests_mock.post.side_effect = requests.exceptions.ConnectionError('timeout')
            with self.assertRaises(UserError):
                sub.action_request_payment()
        self.assertEqual(sub.state, 'draft')

    def test_without_credentials_payment_is_manual(self):
        self.env['ir.config_parameter'].sudo().set_param('mm_subscription.mvola_consumer_key', '')
        sub = self._mvola_subscription()
        with patch(REQUESTS) as requests_mock:
            sub.action_request_payment()
            requests_mock.post.assert_not_called()
        self.assertEqual(sub.state, 'pending')
        self.assertFalse(sub.mvola_correlation_id)
