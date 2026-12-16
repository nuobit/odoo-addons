# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from datetime import datetime
from unittest import mock

from odoo import models
from odoo.tests.common import TransactionCase


class TestResPartnerPricelistWriteDate(TransactionCase):
    """``oxigesti_pricelist_write_date`` tells the price export which
    partners to send again, so a write must move it only when it changes
    the partner's pricelist or ``active``, and a write on several partners
    at once must work.
    """

    def setUp(self):
        super().setUp()
        self.pricelist_1 = self.env["product.pricelist"].create({"name": "Pricelist 1"})
        self.pricelist_2 = self.env["product.pricelist"].create({"name": "Pricelist 2"})
        self.partners = self.env["res.partner"].create(
            [
                {
                    "name": "Customer 1",
                    "property_product_pricelist": self.pricelist_1.id,
                },
                {
                    "name": "Customer 2",
                    "property_product_pricelist": self.pricelist_1.id,
                },
            ]
        )
        self.partners.write({"oxigesti_pricelist_write_date": datetime(2020, 1, 1)})

    def test_write_same_pricelist(self):
        """Writing the pricelist the partner already has keeps its date."""
        partner = self.partners[0]
        partner.write({"property_product_pricelist": self.pricelist_1.id})
        self.assertEqual(partner.oxigesti_pricelist_write_date, datetime(2020, 1, 1))

    def test_write_other_pricelist(self):
        """Writing another pricelist moves the partner's date."""
        partner = self.partners[0]
        partner.write({"property_product_pricelist": self.pricelist_2.id})
        self.assertGreater(partner.oxigesti_pricelist_write_date, datetime(2020, 1, 1))

    def test_write_pricelist_logs_no_warning(self):
        """The pricelist written is compared with the partner's without
        the «Comparing apples and oranges» warning."""
        partner = self.partners[0]
        with mock.patch.object(models._logger, "warning") as warning:
            partner.write({"property_product_pricelist": self.pricelist_2.id})
        warning.assert_not_called()

    def test_archive_several_partners(self):
        """Archiving several partners at once works and moves their dates."""
        self.partners.action_archive()
        self.assertEqual(self.partners.mapped("active"), [False, False])
        self.assertGreater(
            self.partners[0].oxigesti_pricelist_write_date, datetime(2020, 1, 1)
        )
        self.assertGreater(
            self.partners[1].oxigesti_pricelist_write_date, datetime(2020, 1, 1)
        )

    def test_write_same_pricelist_several_partners(self):
        """Writing on several partners the pricelist they already have
        keeps their dates."""
        self.partners.write({"property_product_pricelist": self.pricelist_1.id})
        self.assertEqual(
            self.partners.mapped("oxigesti_pricelist_write_date"),
            [datetime(2020, 1, 1), datetime(2020, 1, 1)],
        )

    def test_write_pricelist_several_partners_one_changes(self):
        """A pricelist written on several partners moves the date of all
        of them when it changes the pricelist of one: the date is written
        with the values of the whole write."""
        self.partners[1].write({"property_product_pricelist": self.pricelist_2.id})
        self.partners[1].write({"oxigesti_pricelist_write_date": datetime(2020, 1, 1)})
        self.partners.write({"property_product_pricelist": self.pricelist_2.id})
        self.assertGreater(
            self.partners[0].oxigesti_pricelist_write_date, datetime(2020, 1, 1)
        )
        self.assertGreater(
            self.partners[1].oxigesti_pricelist_write_date, datetime(2020, 1, 1)
        )
