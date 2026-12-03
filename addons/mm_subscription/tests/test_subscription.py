from datetime import date, timedelta

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .common import MmSubscriptionCommon


@tagged('post_install', '-at_install')
class TestSubscription(MmSubscriptionCommon):

    # --- Champs calculés et séquence ---
    def test_reference_amount_and_end_date(self):
        monthly = self._create_subscription(start_date=date(2026, 1, 31))
        self.assertTrue(monthly.name.startswith('ABO/'))
        self.assertEqual(monthly.amount, 10000)
        self.assertEqual(monthly.end_date, date(2026, 2, 28))

        yearly = self._create_subscription(plan='yearly', start_date=date(2026, 3, 1))
        self.assertEqual(yearly.amount, 100000)
        self.assertEqual(yearly.end_date, date(2027, 3, 1))
        self.assertNotEqual(monthly.name, yearly.name)

    # --- Contrainte sur le numéro ---
    def test_phone_must_match_operator(self):
        for operator, phone in [('orange', '0341234567'), ('mvola', '0321234567'),
                                ('airtel', '033123456'), ('airtel', '033abc4567')]:
            with self.subTest(operator=operator, phone=phone):
                with self.assertRaises(ValidationError):
                    self._create_subscription(operator=operator, phone=phone)
        self._create_subscription(operator='mvola', phone='0381234567')
        self._create_subscription(operator='airtel', phone='0331234567')

    # --- Cycle de vie et facture ---
    def test_payment_creates_posted_invoice(self):
        sub = self._create_subscription(plan='yearly')
        sub.action_request_payment()
        self.assertEqual(sub.state, 'pending')

        sub.with_user(self.manager).action_confirm_payment()
        self.assertEqual(sub.state, 'paid')
        invoice = sub.invoice_id
        self.assertTrue(invoice)
        self.assertEqual(invoice.state, 'posted')
        self.assertEqual(invoice.move_type, 'out_invoice')
        self.assertEqual(invoice.partner_id, self.customer)
        self.assertEqual(invoice.amount_total, 100000)
        self.assertEqual(invoice.invoice_origin, sub.name)

    def test_cannot_pay_twice_or_from_draft(self):
        sub = self._create_subscription()
        with self.assertRaises(UserError):
            sub.with_user(self.manager).action_confirm_payment()
        sub.action_request_payment()
        sub.with_user(self.manager).action_confirm_payment()
        with self.assertRaises(UserError):
            sub.with_user(self.manager).action_confirm_payment()

    # --- Droits d'accès ---
    def test_user_cannot_confirm_payment(self):
        sub = self._create_subscription()
        sub.action_request_payment()
        with self.assertRaises(AccessError):
            sub.with_user(self.user).action_confirm_payment()
        self.assertEqual(sub.state, 'pending')

    def test_only_manager_can_delete(self):
        sub = self._create_subscription()
        with self.assertRaises(AccessError):
            sub.with_user(self.user).unlink()
        sub.with_user(self.manager).unlink()
        self.assertFalse(sub.exists())

    def test_paid_subscription_cannot_be_deleted(self):
        sub = self._create_subscription()
        sub.action_request_payment()
        sub.with_user(self.manager).action_confirm_payment()
        with self.assertRaises(UserError):
            sub.with_user(self.manager).unlink()

    # --- Action planifiée ---
    def test_cron_cancels_expired_subscriptions(self):
        expired = self._create_subscription(start_date=date.today() - timedelta(days=60))
        current = self._create_subscription()
        self.env['mm.subscription']._cron_expire_subscriptions()
        self.assertEqual(expired.state, 'cancelled')
        self.assertEqual(current.state, 'draft')

    # --- Héritage res.partner ---
    def test_partner_subscription_count(self):
        self._create_subscription()
        self._create_subscription(plan='yearly')
        customer = self.customer.with_user(self.user)
        self.assertEqual(customer.mm_subscription_count, 2)
        action = customer.action_view_mm_subscriptions()
        self.assertEqual(self.env['mm.subscription'].search_count(action['domain']), 2)

    # --- Rapport PDF ---
    def test_receipt_report_renders(self):
        sub = self._create_subscription()
        sub.action_request_payment()
        sub.with_user(self.manager).action_confirm_payment()
        html, _fmt = self.env['ir.actions.report']._render_qweb_html(
            'mm_subscription.action_report_mm_subscription', sub.ids)
        self.assertIn(sub.name, html.decode())
        self.assertIn(sub.invoice_id.name, html.decode())
