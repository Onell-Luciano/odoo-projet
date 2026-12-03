from odoo.addons.account.tests.common import AccountTestInvoicingCommon
from odoo.tests.common import new_test_user


class MmSubscriptionCommon(AccountTestInvoicingCommon):
    """Base commune : une société avec plan comptable, un utilisateur et un responsable."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        company = cls.company_data['company']
        cls.user = new_test_user(
            cls.env, login='mm_user', groups='mm_subscription.group_mm_user',
            company_id=company.id, company_ids=[company.id])
        cls.manager = new_test_user(
            cls.env, login='mm_manager', groups='mm_subscription.group_mm_manager',
            company_id=company.id, company_ids=[company.id])
        cls.customer = cls.env['res.partner'].create({'name': 'Rakoto Jean'})
        # L'utilisateur par défaut des tests comptables doit aussi accéder au module
        cls.env.user.groups_id += cls.env.ref('mm_subscription.group_mm_manager')

    def _create_subscription(self, user=None, **vals):
        values = {
            'partner_id': self.customer.id,
            'operator': 'orange',
            'phone': '032 12 345 67',
        }
        values.update(vals)
        return self.env['mm.subscription'].with_user(user or self.user).create(values)
