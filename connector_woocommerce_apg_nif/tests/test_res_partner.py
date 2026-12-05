# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests import SavepointCase


class TestResPartnerNif(SavepointCase):
    def test_nif_is_kept_in_upper_case_without_separators(self):
        partner = self.env["res.partner"].create(
            {"name": "WooCommerce clinic", "vat": "b-1234 5674"}
        )
        self.assertEqual(partner.woocommerce_nif, "B12345674")

    def test_nif_keeps_its_country_code(self):
        partner = self.env["res.partner"].create(
            {"name": "WooCommerce clinic", "vat": "es b-12345674"}
        )
        self.assertEqual(partner.woocommerce_nif, "ESB12345674")

    def test_nie_keeps_its_letter(self):
        partner = self.env["res.partner"].create(
            {"name": "WooCommerce buyer", "vat": "X1234567L"}
        )
        self.assertEqual(partner.woocommerce_nif, "X1234567L")

    def test_nif_follows_a_changed_vat_number(self):
        partner = self.env["res.partner"].create(
            {"name": "WooCommerce clinic", "vat": "B12345674"}
        )
        partner.vat = "ESX1234567L"
        self.assertEqual(partner.woocommerce_nif, "ESX1234567L")

    def test_contact_without_a_vat_number_has_no_nif(self):
        partner = self.env["res.partner"].create({"name": "WooCommerce buyer"})
        self.assertFalse(partner.woocommerce_nif)
