# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.exceptions import UserError, ValidationError

from .common import WooCommerceCase


class TestBackendSalesperson(WooCommerceCase):
    def test_backend_refuses_a_portal_user_as_salesperson(self):
        portal_user = self.env["res.users"].create(
            {
                "name": "WooCommerce portal user",
                "login": "portal_user_test",
                "company_id": self.backend.company_id.id,
                "company_ids": [(6, 0, self.backend.company_id.ids)],
                "groups_id": [(6, 0, [self.env.ref("base.group_portal").id])],
            }
        )
        with self.assertRaisesRegex(
            ValidationError,
            "must be an internal user; WooCommerce portal user is not one",
        ):
            self.backend.salesperson_id = portal_user

    def test_backend_refuses_a_salesperson_of_another_company(self):
        company = self.env["res.company"].create({"name": "Other company"})
        other_company_user = self.env["res.users"].create(
            {
                "name": "Other company user",
                "login": "other_company_user_test",
                "company_id": company.id,
                "company_ids": [(6, 0, company.ids)],
            }
        )
        with self.assertRaises(UserError):
            self.backend.salesperson_id = other_company_user

    def test_backend_takes_an_internal_user_of_its_company(self):
        internal_user = self.env["res.users"].create(
            {
                "name": "WooCommerce internal user",
                "login": "internal_user_test",
                "company_id": self.backend.company_id.id,
                "company_ids": [(6, 0, self.backend.company_id.ids)],
            }
        )
        self.backend.salesperson_id = internal_user
        self.assertEqual(self.backend.salesperson_id, internal_user)
