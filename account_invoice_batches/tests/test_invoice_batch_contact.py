# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests import SavepointCase
from odoo.tools.safe_eval import safe_eval


class TestInvoiceBatchContact(SavepointCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.customer = cls.env["res.partner"].create(
            {"name": "Customer", "is_company": True}
        )
        cls.contact_without_email = cls.env["res.partner"].create(
            {"name": "Contact without e-mail", "parent_id": cls.customer.id}
        )
        other_customer = cls.env["res.partner"].create(
            {"name": "Other customer", "is_company": True}
        )
        cls.other_customer_contact = cls.env["res.partner"].create(
            {
                "name": "Other customer's contact",
                "parent_id": other_customer.id,
                "email": "other.contact@example.com",
            }
        )

    def test_invoice_offers_a_contact_without_email(self):
        view_fields = self.env["account.move"].fields_view_get(view_type="form")[
            "fields"
        ]
        domain = safe_eval(
            view_fields["invoice_batch_email_partner_id"]["domain"],
            {"partner_id": self.customer.id},
        )
        self.assertIn(
            self.contact_without_email, self.env["res.partner"].search(domain)
        )

    def test_customer_offers_a_contact_without_email(self):
        view_fields = self.env["res.partner"].fields_view_get(view_type="form")[
            "fields"
        ]
        domain = safe_eval(
            view_fields["invoice_batch_email_partner_id"]["domain"],
            {"active_id": self.customer.id},
        )
        self.assertIn(
            self.contact_without_email, self.env["res.partner"].search(domain)
        )

    def test_invoice_does_not_offer_another_customers_contact(self):
        view_fields = self.env["account.move"].fields_view_get(view_type="form")[
            "fields"
        ]
        domain = safe_eval(
            view_fields["invoice_batch_email_partner_id"]["domain"],
            {"partner_id": self.customer.id},
        )
        self.assertNotIn(
            self.other_customer_contact, self.env["res.partner"].search(domain)
        )

    def test_customer_does_not_offer_another_customers_contact(self):
        view_fields = self.env["res.partner"].fields_view_get(view_type="form")[
            "fields"
        ]
        domain = safe_eval(
            view_fields["invoice_batch_email_partner_id"]["domain"],
            {"active_id": self.customer.id},
        )
        self.assertNotIn(
            self.other_customer_contact, self.env["res.partner"].search(domain)
        )
