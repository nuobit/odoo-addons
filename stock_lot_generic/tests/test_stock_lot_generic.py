# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo_test_helper import FakeModelLoader

from odoo.exceptions import ValidationError
from odoo.tests.common import Form, SavepointCase


class StockLotGenericCase(SavepointCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # the tests check English messages
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.product = cls._create_product("Mask", "lot")

    @classmethod
    def _create_product(cls, name, tracking):
        return cls.env["product.product"].create(
            {"name": name, "type": "product", "tracking": tracking}
        )

    def _create_lot(self, name, **values):
        return self.env["stock.production.lot"].create(
            {
                "name": name,
                "product_id": self.product.id,
                "company_id": self.env.company.id,
                **values,
            }
        )


class TestStockLotGeneric(StockLotGenericCase):
    def test_form_shows_generic_lot_only_when_tracked_by_lots(self):
        lot_form = Form(self.env["stock.production.lot"])
        lot_form.product_id = self._create_product("Concentrator", "serial")
        self.assertTrue(lot_form._get_modifier("is_generic", "invisible"))
        lot_form.product_id = self.product
        self.assertFalse(lot_form._get_modifier("is_generic", "invisible"))

    def test_product_with_real_lots_can_have_a_generic_lot(self):
        self._create_lot("LOT-1")
        lot = self._create_lot("NO-LOT", is_generic=True)
        self.assertTrue(lot.is_generic)

    def test_second_generic_lot_of_a_product_is_refused(self):
        self._create_lot("NO-LOT", is_generic=True)
        lot_form = Form(self._create_lot("LOT-1"))
        lot_form.is_generic = True
        with self.assertRaisesRegex(ValidationError, "already has a generic lot"):
            lot_form.save()

    def test_generic_lot_cannot_change_to_a_product_that_has_one(self):
        self._create_lot("NO-LOT", is_generic=True)
        other_product = self._create_product("Cannula", "lot")
        lot_form = Form(
            self._create_lot("LOT-1", product_id=other_product.id, is_generic=True)
        )
        lot_form.product_id = self.product
        with self.assertRaisesRegex(ValidationError, "already has a generic lot"):
            lot_form.save()

    def test_another_product_can_have_its_generic_lot(self):
        self._create_lot("NO-LOT", is_generic=True)
        other_product = self._create_product("Cannula", "lot")
        lot = self._create_lot("NO-LOT", product_id=other_product.id, is_generic=True)
        self.assertTrue(lot.is_generic)

    def test_another_company_can_have_its_generic_lot(self):
        self._create_lot("NO-LOT", is_generic=True)
        other_company = self.env["res.company"].create({"name": "Other Company"})
        lot = self._create_lot("NO-LOT", company_id=other_company.id, is_generic=True)
        self.assertTrue(lot.is_generic)

    def test_copy_of_a_generic_lot_is_not_generic(self):
        lot = self._create_lot("NO-LOT", is_generic=True)
        self.assertFalse(lot.copy({"name": "LOT-1"}).is_generic)

    def test_lot_of_a_product_tracked_by_serial_cannot_be_generic(self):
        product = self._create_product("Concentrator", "serial")
        lot = self._create_lot("SN-1", product_id=product.id)
        with self.assertRaisesRegex(ValidationError, "is not tracked by lots"):
            lot.is_generic = True

    def test_generic_lot_cannot_change_to_a_product_tracked_by_serial(self):
        lot_form = Form(self._create_lot("NO-LOT", is_generic=True))
        lot_form.product_id = self._create_product("Concentrator", "serial")
        with self.assertRaisesRegex(ValidationError, "is not tracked by lots"):
            lot_form.save()


class TestStockLotGenericArchived(StockLotGenericCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.loader = FakeModelLoader(cls.env, cls.__module__)
        cls.loader.backup_registry()
        cls.addClassCleanup(cls.loader.restore_registry)
        from .fake_models import StockProductionLot

        cls.loader.update_registry((StockProductionLot,))

    def test_archived_generic_lot_counts(self):
        self._create_lot("NO-LOT", is_generic=True).action_archive()
        lot = self._create_lot("LOT-1")
        with self.assertRaisesRegex(ValidationError, "already has a generic lot"):
            lot.is_generic = True
