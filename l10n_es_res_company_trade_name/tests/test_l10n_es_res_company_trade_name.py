# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests import tagged
from odoo.tests.common import Form, TransactionCase

from odoo.addons.l10n_es_res_company_trade_name import post_init_hook


# After every module: a module installed with this one may ask a company's
# contact for more, such as an e-mail
@tagged("post_install", "-at_install")
class TestL10nEsResCompanyTradeName(TransactionCase):
    # What the company and its contact say

    def test_company_trade_name_is_written_on_its_contact(self):
        company = self.env["res.company"].create(
            {"name": "Test Legal Name SL", "email": "info@legal-name.example.com"}
        )

        with Form(company) as company_form:
            company_form.trade_name = "Test Brand"

        self.assertEqual(company.partner_id.comercial, "Test Brand")

    def test_contact_trade_name_is_the_company_trade_name(self):
        company = self.env["res.company"].create(
            {"name": "Test Legal Name SL", "email": "info@legal-name.example.com"}
        )

        company.partner_id.comercial = "Test Brand"

        self.assertEqual(company.trade_name, "Test Brand")
        # Stored on the company too: a search finds it
        self.assertEqual(
            self.env["res.company"].search([("trade_name", "=", "Test Brand")]),
            company,
        )

    def test_foreign_company_trade_name_is_written_on_its_contact(self):
        company = self.env["res.company"].create(
            {
                "name": "Test Legal Name AG",
                "email": "info@legal-name.example.com",
                "country_id": self.env.ref("base.ch").id,
            }
        )

        company.trade_name = "Test Brand"

        self.assertEqual(company.partner_id.comercial, "Test Brand")

    def test_company_keeps_its_own_label(self):
        field = self.env["ir.model.fields"]._get("res.company", "trade_name")

        self.assertEqual(field.field_description, "Trade Name")

    # The install, on the trade names the companies already have

    def _write_trade_names_before_the_module(
        self, company, company_trade_name, contact_trade_name
    ):
        # Before this module the company had a trade name of its own, apart
        # from its contact's: both columns are written as they were then
        self.env.flush_all()
        self.env.cr.execute(
            "UPDATE res_company SET trade_name = %s WHERE id = %s",
            (company_trade_name, company.id),
        )
        self.env.cr.execute(
            "UPDATE res_partner SET comercial = %s WHERE id = %s",
            (contact_trade_name, company.partner_id.id),
        )
        self.env.invalidate_all()

    def test_install_gives_the_contact_the_company_trade_name(self):
        company = self.env["res.company"].create(
            {"name": "Test Legal Name SL", "email": "info@legal-name.example.com"}
        )
        self._write_trade_names_before_the_module(company, "Test Brand", None)

        post_init_hook(self.env.cr, self.env.registry)

        self.assertEqual(company.partner_id.comercial, "Test Brand")
        self.assertEqual(company.trade_name, "Test Brand")

    def test_install_gives_the_company_its_contact_trade_name(self):
        company = self.env["res.company"].create(
            {"name": "Test Legal Name SL", "email": "info@legal-name.example.com"}
        )
        self._write_trade_names_before_the_module(company, None, "Test Brand")

        post_init_hook(self.env.cr, self.env.registry)

        self.assertEqual(company.trade_name, "Test Brand")
        self.assertEqual(company.partner_id.comercial, "Test Brand")

    def test_install_keeps_the_contact_trade_name_when_both_differ(self):
        company = self.env["res.company"].create(
            {"name": "Test Legal Name SL", "email": "info@legal-name.example.com"}
        )
        self._write_trade_names_before_the_module(
            company, "Test Company Brand", "Test Contact Brand"
        )

        post_init_hook(self.env.cr, self.env.registry)

        self.assertEqual(company.trade_name, "Test Contact Brand")
        self.assertEqual(company.partner_id.comercial, "Test Contact Brand")

    def test_install_reaches_an_archived_company(self):
        company = self.env["res.company"].create(
            {"name": "Test Legal Name SL", "email": "info@legal-name.example.com"}
        )
        company.active = False
        self._write_trade_names_before_the_module(company, "Test Brand", None)

        post_init_hook(self.env.cr, self.env.registry)

        self.assertEqual(company.partner_id.comercial, "Test Brand")
