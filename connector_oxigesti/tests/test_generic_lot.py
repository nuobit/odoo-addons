# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import datetime
from unittest import SkipTest

from odoo_test_helper import FakeModelLoader

from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import Form, tagged

from .common import OxigestiCase


@tagged("post_install", "-at_install")
class TestServiceWithoutLot(OxigestiCase):
    def test_generic_lot_is_used_before_the_one_with_the_name(self):
        product = self._create_product("MASK")
        lot = self._create_lot(product, "OLD-NAME", is_generic=True)
        self._create_lot(product, "NO-LOT")
        order = self._import_service((product, ""))
        self.assertEqual(order.state, "done")
        self.assertEqual(order.picking_ids.state, "done")
        self.assertEqual(order.picking_ids.move_line_ids.lot_id, lot)

    def test_generic_lot_is_used_after_changing_the_name(self):
        product = self._create_product("MASK")
        lot = self._create_lot(product, "NO-LOT", is_generic=True)
        self.backend.generic_lot_name = "NEW-NAME"
        order = self._import_service((product, ""))
        self.assertEqual(order.picking_ids.move_line_ids.lot_id, lot)

    def test_lot_with_the_name_is_used_and_marked(self):
        product = self._create_product("MASK")
        lot = self._create_lot(product, "NO-LOT")
        order = self._import_service((product, ""))
        self.assertEqual(order.state, "done")
        self.assertEqual(order.picking_ids.state, "done")
        self.assertEqual(order.picking_ids.move_line_ids.lot_id, lot)
        self.assertTrue(lot.is_generic)

    def test_missing_lot_is_created_as_generic(self):
        product = self._create_product("MASK")
        order = self._import_service((product, ""))
        self.assertEqual(order.state, "done")
        self.assertEqual(order.picking_ids.state, "done")
        lot = order.picking_ids.move_line_ids.lot_id
        self.assertEqual(lot.name, "NO-LOT")
        self.assertTrue(lot.is_generic)

    def test_generic_lot_of_another_product_is_not_used(self):
        other_lot = self._create_lot(
            self._create_product("CANNULA"), "NO-LOT", is_generic=True
        )
        product = self._create_product("MASK")
        order = self._import_service((product, ""))
        lot = order.picking_ids.move_line_ids.lot_id
        self.assertEqual(lot.product_id, product)
        self.assertNotEqual(lot, other_lot)

    def test_each_company_has_its_generic_lot(self):
        product = self._create_product("MASK", company_id=False)
        lot = self.backend._create_generic_lot(product)
        other_company = self.env["res.company"].create({"name": "Other Company"})
        self.backend.company_id = other_company
        self.assertFalse(self.backend._find_generic_lot(product))
        other_lot = self.backend._create_generic_lot(product)
        self.assertEqual(other_lot.company_id, other_company)
        self.assertEqual(self.backend._find_generic_lot(product), other_lot)
        self.assertNotEqual(lot, other_lot)

    def test_generic_lot_already_marked_is_not_written(self):
        product = self._create_product("MASK")
        lot = self._create_lot(product, "NO-LOT", is_generic=True)
        lot.flush()
        self.env.cr.execute(
            "UPDATE stock_production_lot SET write_date = '2026-01-01' WHERE id = %s",
            (lot.id,),
        )
        self._import_service((product, ""))
        lot.flush()
        lot.invalidate_cache()
        self.assertEqual(lot.write_date, datetime.datetime(2026, 1, 1))

    def test_missing_lot_is_refused_if_the_operation_type_creates_none(self):
        product = self._create_product("MASK")
        self.warehouse.out_type_id.use_create_lots = False
        with self.assertRaisesRegex(AssertionError, "creation of Lot/Serial number"):
            self._import_service((product, ""))

    def test_lot_with_the_name_is_refused_if_the_operation_type_uses_none(self):
        product = self._create_product("MASK")
        lot = self._create_lot(product, "NO-LOT")
        self.warehouse.out_type_id.use_existing_lots = False
        with self.assertRaisesRegex(AssertionError, "use of existing Lot/Serial"):
            self._import_service((product, ""))
        self.assertFalse(lot.is_generic)

    def test_product_tracked_by_serial_gets_no_generic_lot(self):
        product = self._create_product("CONCENTRATOR", tracking="serial")
        with self.assertRaisesRegex(UserError, "supply a Lot/Serial number"):
            self._import_service((product, ""))

    def test_generic_lot_name_is_required(self):
        backend_form = Form(self.backend)
        backend_form.generic_lot_name = False
        with self.assertRaisesRegex(AssertionError, "generic_lot_name is a required"):
            backend_form.save()


@tagged("post_install", "-at_install")
class TestServiceWithLot(OxigestiCase):
    def test_lot_of_the_service_is_used_and_not_marked(self):
        product = self._create_product("MASK")
        self._create_lot(product, "NO-LOT", is_generic=True)
        lot = self._create_lot(product, "LOT-1")
        order = self._import_service((product, "LOT-1"))
        self.assertEqual(order.picking_ids.state, "done")
        self.assertEqual(order.picking_ids.move_line_ids.lot_id, lot)
        self.assertFalse(lot.is_generic)

    def test_lot_of_the_service_is_created_and_not_marked(self):
        product = self._create_product("MASK")
        order = self._import_service((product, "LOT-1"))
        self.assertEqual(order.picking_ids.state, "done")
        lot = order.picking_ids.move_line_ids.lot_id
        self.assertEqual(lot.name, "LOT-1")
        self.assertFalse(lot.is_generic)

    def test_each_line_gets_its_lot(self):
        mask = self._create_product("MASK")
        cannula = self._create_product("CANNULA")
        gauze = self._create_product("GAUZE", tracking="none")
        order = self._import_service((mask, ""), (cannula, "LOT-1"), (gauze, ""))
        self.assertEqual(order.picking_ids.state, "done")
        lines = order.picking_ids.move_line_ids
        self.assertEqual(
            {line.product_id.default_code: line.lot_id.name for line in lines},
            {"MASK": "NO-LOT", "CANNULA": "LOT-1", "GAUZE": False},
        )

    def test_lots_of_the_service_are_exported(self):
        mask = self._create_product("MASK")
        self._create_lot(mask, "OLD-NAME", is_generic=True)
        self._create_lot(mask, "LOT-1")
        cannula = self._create_product("CANNULA")
        self._create_lot(cannula, "LOT-2")
        self._import_service((mask, ""), (cannula, "LOT-2"))
        self.assertEqual(
            self._get_exported_lots(), {("MASK", "OLD-NAME"), ("CANNULA", "LOT-2")}
        )

    def test_generic_lot_created_by_the_import_is_not_exported_with_it(self):
        mask = self._create_product("MASK")
        cannula = self._create_product("CANNULA")
        self._create_lot(cannula, "LOT-1")
        self._import_service((mask, ""), (cannula, "LOT-1"))
        self.assertEqual(self._get_exported_lots(), {("CANNULA", "LOT-1")})


@tagged("post_install", "-at_install")
class TestServiceWithoutLotArchived(OxigestiCase):
    """The lots can be archived, as another module lets the user do."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.loader = FakeModelLoader(cls.env, cls.__module__)
        cls.loader.backup_registry()
        cls.addClassCleanup(cls.loader.restore_registry)
        from odoo.addons.stock_lot_generic.tests.fake_models import StockProductionLot

        cls.loader.update_registry((StockProductionLot,))

    def test_archived_generic_lot_is_used(self):
        product = self._create_product("MASK")
        lot = self._create_lot(product, "OLD-NAME", is_generic=True)
        lot.action_archive()
        order = self._import_service((product, ""))
        self.assertEqual(order.picking_ids.state, "done")
        self.assertEqual(order.picking_ids.move_line_ids.lot_id, lot)

    def test_archived_lot_with_the_name_is_used_and_marked(self):
        product = self._create_product("MASK")
        lot = self._create_lot(product, "NO-LOT")
        lot.action_archive()
        order = self._import_service((product, ""))
        self.assertEqual(order.picking_ids.state, "done")
        self.assertEqual(order.picking_ids.move_line_ids.lot_id, lot)
        self.assertTrue(lot.is_generic)


@tagged("post_install", "-at_install")
class TestServiceExpiry(OxigestiCase):
    """The lots need a removal date, which a module out of the connector asks."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        installed = cls.env["ir.module.module"]._installed()
        if "product_expiry_removal_required_generic_lot" not in installed:
            raise SkipTest(
                "product_expiry_removal_required_generic_lot is not installed"
            )

    def test_generic_lot_is_used(self):
        product = self._create_product("MASK", use_expiration_date=True)
        lot = self._create_lot(product, "NO-LOT", is_generic=True)
        order = self._import_service((product, ""))
        self.assertEqual(order.state, "done")
        self.assertEqual(order.picking_ids.state, "done")
        self.assertEqual(order.picking_ids.move_line_ids.lot_id, lot)

    def test_expired_lot_with_the_name_is_used_and_loses_its_dates(self):
        product = self._create_product("MASK", use_expiration_date=True)
        lot = self._create_lot(
            product,
            "NO-LOT",
            expiration_date="2024-01-31 00:00:00",
            removal_date="2024-01-31 00:00:00",
        )
        order = self._import_service((product, ""))
        self.assertEqual(order.state, "done")
        self.assertEqual(order.picking_ids.state, "done")
        self.assertEqual(order.picking_ids.move_line_ids.lot_id, lot)
        self.assertTrue(lot.is_generic)
        self.assertFalse(lot.expiration_date)
        self.assertFalse(lot.removal_date)

    def test_missing_lot_is_created_as_generic_without_dates(self):
        product = self._create_product("MASK", use_expiration_date=True)
        order = self._import_service((product, ""))
        self.assertEqual(order.state, "done")
        self.assertEqual(order.picking_ids.state, "done")
        lot = order.picking_ids.move_line_ids.lot_id
        self.assertEqual(lot.name, "NO-LOT")
        self.assertTrue(lot.is_generic)
        self.assertFalse(lot.removal_date)

    def test_lot_of_the_service_still_needs_its_removal_date(self):
        product = self._create_product("MASK", use_expiration_date=True)
        with self.assertRaisesRegex(ValidationError, "Removal date is required"):
            self._import_service((product, "LOT-1"))
