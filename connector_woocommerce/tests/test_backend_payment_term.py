# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.exceptions import UserError

from .common import WooCommerceCase


class TestBackendPaymentTerm(WooCommerceCase):
    def test_backend_refuses_a_payment_term_of_another_company(self):
        company = self.env["res.company"].create({"name": "Other company"})
        payment_term = self.env["account.payment.term"].create(
            {"name": "Other company payment term", "company_id": company.id}
        )
        with self.assertRaises(UserError):
            self.backend.payment_term_id = payment_term

    def test_backend_takes_a_payment_term_of_its_company(self):
        payment_term = self.env["account.payment.term"].create(
            {
                "name": "Backend company payment term",
                "company_id": self.backend.company_id.id,
            }
        )
        self.backend.payment_term_id = payment_term
        self.assertEqual(self.backend.payment_term_id, payment_term)

    def test_backend_takes_a_shared_payment_term(self):
        payment_term = self.env["account.payment.term"].create(
            {"name": "Shared payment term"}
        )
        self.backend.payment_term_id = payment_term
        self.assertEqual(self.backend.payment_term_id, payment_term)
