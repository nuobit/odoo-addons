# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo.tests import tagged
from odoo.tests.common import Form, TransactionCase


# After every module: a module installed with this one may ask a company's
# contact for more, such as an e-mail
@tagged("post_install", "-at_install")
class TestResCompanyTradeName(TransactionCase):
    def test_company_form_takes_the_trade_name(self):
        with Form(self.env["res.company"]) as company_form:
            company_form.name = "Test Legal Name SL"
            company_form.email = "info@legal-name.example.com"
            company_form.trade_name = "Test Brand"
        company = company_form.save()

        self.assertEqual(company.trade_name, "Test Brand")
        self.assertEqual(company.name, "Test Legal Name SL")

    def test_company_with_trade_name_shows_it(self):
        company = self.env["res.company"].create(
            {
                "name": "Test Legal Name SL",
                "email": "info@legal-name.example.com",
                "trade_name": "Test Brand",
            }
        )

        self.assertEqual(company._get_trade_name_or_name(), "Test Brand")

    def test_company_without_trade_name_shows_its_name(self):
        company = self.env["res.company"].create(
            {"name": "Test Legal Name SL", "email": "info@legal-name.example.com"}
        )

        self.assertEqual(company._get_trade_name_or_name(), "Test Legal Name SL")

    def test_company_with_cleared_trade_name_shows_its_name(self):
        company = self.env["res.company"].create(
            {
                "name": "Test Legal Name SL",
                "email": "info@legal-name.example.com",
                "trade_name": "Test Brand",
            }
        )

        company.trade_name = False

        self.assertEqual(company._get_trade_name_or_name(), "Test Legal Name SL")
