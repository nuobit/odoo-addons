# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import json

from lxml import etree
from odoo_test_helper import FakeModelLoader

from odoo.exceptions import ValidationError
from odoo.tests.common import Form, SavepointCase

from ..hooks import post_init_hook


class GenericLotDatesCase(SavepointCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # the tests check English messages
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.product = cls.env["product.product"].create(
            {
                "name": "Mask",
                "type": "product",
                "tracking": "lot",
                "use_expiration_date": True,
            }
        )
        cls.product_with_days = cls.env["product.product"].create(
            {
                "name": "Cannula",
                "type": "product",
                "tracking": "lot",
                "use_expiration_date": True,
                "expiration_time": 40,
                "use_time": 30,
                "removal_time": 20,
                "alert_time": 10,
            }
        )

    def _create_lot(self, product, name, **values):
        return self.env["stock.production.lot"].create(
            {
                "name": name,
                "product_id": product.id,
                "company_id": self.env.company.id,
                **values,
            }
        )

    def _assert_no_dates(self, lot):
        self.assertFalse(lot.expiration_date)
        self.assertFalse(lot.use_date)
        self.assertFalse(lot.removal_date)
        self.assertFalse(lot.alert_date)


class TestGenericLotDates(GenericLotDatesCase):
    def test_generic_lot_made_by_hand_has_no_dates(self):
        lot_form = Form(self.env["stock.production.lot"])
        lot_form.product_id = self.product_with_days
        self.assertTrue(lot_form.removal_date)
        lot_form.is_generic = True
        self._assert_no_dates(lot_form.save())

    def test_generic_lot_made_by_code_has_no_dates(self):
        lot = self._create_lot(self.product_with_days, "NO-LOT", is_generic=True)
        self._assert_no_dates(lot)

    def test_generic_lot_made_from_a_file_has_no_dates(self):
        result = self.env["stock.production.lot"].load(
            ["name", "product_id/.id", "company_id/.id", "is_generic"],
            [["NO-LOT", self.product_with_days.id, self.env.company.id, "1"]],
        )
        lot = self.env["stock.production.lot"].browse(result["ids"])
        self.assertTrue(lot.is_generic)
        self._assert_no_dates(lot)

    def test_generic_lot_that_changes_its_product_takes_no_dates(self):
        lot_form = Form(self._create_lot(self.product, "NO-LOT", is_generic=True))
        lot_form.product_id = self.product_with_days
        self._assert_no_dates(lot_form.save())

    def test_marking_a_lot_by_hand_empties_its_dates(self):
        lot = self._create_lot(self.product_with_days, "LOT-1")
        with Form(lot) as lot_form:
            lot_form.is_generic = True
        self._assert_no_dates(lot)

    def test_marking_a_lot_by_code_empties_its_dates(self):
        lot = self._create_lot(self.product_with_days, "LOT-1")
        lot.is_generic = True
        self._assert_no_dates(lot)

    def test_marking_a_lot_and_setting_a_date_is_refused(self):
        lot = self._create_lot(self.product_with_days, "LOT-1")
        with self.assertRaisesRegex(ValidationError, "is generic and cannot have"):
            lot.write({"is_generic": True, "removal_date": "2030-01-31 00:00:00"})

    def test_file_with_a_generic_lot_and_a_date_is_refused(self):
        result = self.env["stock.production.lot"].load(
            ["name", "product_id/.id", "company_id/.id", "is_generic", "removal_date"],
            [
                [
                    "NO-LOT",
                    self.product.id,
                    self.env.company.id,
                    "1",
                    "2030-01-31 00:00:00",
                ]
            ],
        )
        self.assertFalse(result["ids"])
        self.assertIn("is generic and cannot have", result["messages"][0]["message"])

    def test_any_date_on_a_generic_lot_is_refused(self):
        lot = self._create_lot(self.product, "NO-LOT", is_generic=True)
        for date in ("expiration_date", "use_date", "removal_date", "alert_date"):
            # the savepoint takes back each date, so the next one is refused by itself
            with self.assertRaisesRegex(
                ValidationError, "is generic and cannot have"
            ), self.env.cr.savepoint():
                lot[date] = "2030-01-31 00:00:00"

    def test_date_from_the_inventory_screen_is_refused(self):
        lot = self._create_lot(self.product, "NO-LOT", is_generic=True)
        warehouse = self.env["stock.warehouse"].create(
            {"name": "Expiry Warehouse", "code": "EXP"}
        )
        quant = (
            self.env["stock.quant"]
            .with_context(inventory_mode=True)
            .create(
                {
                    "product_id": self.product.id,
                    "location_id": warehouse.lot_stock_id.id,
                    "lot_id": lot.id,
                    "inventory_quantity": 1,
                }
            )
        )
        with self.assertRaisesRegex(ValidationError, "is generic and cannot have"):
            quant.removal_date = "2030-01-31 00:00:00"

    def test_form_asks_for_the_removal_date_when_unmarking_a_lot(self):
        lot = self._create_lot(self.product, "NO-LOT", is_generic=True)
        lot_form = Form(lot)
        self.assertFalse(lot_form._get_modifier("removal_date", "required"))
        lot_form.is_generic = False
        self.assertTrue(lot_form._get_modifier("removal_date", "required"))

    def test_unmarking_a_lot_without_removal_date_is_refused(self):
        lot = self._create_lot(self.product, "NO-LOT", is_generic=True)
        with self.assertRaisesRegex(ValidationError, "Removal date is required"):
            lot.is_generic = False

    def test_form_hides_the_dates_of_a_generic_lot(self):
        arch = self.env["stock.production.lot"].fields_view_get(view_type="form")[
            "arch"
        ]
        page = etree.fromstring(arch).xpath("//page[@name='expiration_dates']")[0]
        invisible = json.loads(page.get("modifiers"))["invisible"]
        lot = self._create_lot(self.product_with_days, "LOT-1")
        self.assertFalse(lot.filtered_domain(invisible))
        lot.is_generic = True
        self.assertEqual(lot.filtered_domain(invisible), lot)

    def test_real_lot_still_needs_its_removal_date(self):
        with self.assertRaisesRegex(ValidationError, "Removal date is required"):
            self._create_lot(self.product, "LOT-1")

    def test_lots_created_together_keep_their_order_and_their_dates(self):
        lots = self.env["stock.production.lot"].create(
            [
                {
                    "name": "LOT-1",
                    "product_id": self.product_with_days.id,
                    "company_id": self.env.company.id,
                },
                {
                    "name": "NO-LOT",
                    "product_id": self.product_with_days.id,
                    "company_id": self.env.company.id,
                    "is_generic": True,
                },
                {
                    "name": "LOT-2",
                    "product_id": self.product_with_days.id,
                    "company_id": self.env.company.id,
                },
            ]
        )
        self.assertEqual(lots.mapped("name"), ["LOT-1", "NO-LOT", "LOT-2"])
        self.assertTrue(lots[0].removal_date)
        self.assertFalse(lots[1].removal_date)
        self.assertTrue(lots[2].removal_date)

    def test_copy_of_a_generic_lot_takes_the_dates_of_its_product(self):
        lot = self._create_lot(self.product_with_days, "NO-LOT", is_generic=True)
        self.assertTrue(lot.copy({"name": "LOT-1"}).removal_date)


class TestGenericLotDatesHook(GenericLotDatesCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.loader = FakeModelLoader(cls.env, cls.__module__)
        cls.loader.backup_registry()
        cls.addClassCleanup(cls.loader.restore_registry)
        from odoo.addons.stock_lot_generic.tests.fake_models import StockProductionLot

        cls.loader.update_registry((StockProductionLot,))

    def test_dates_of_the_generic_lots_before_the_module_are_emptied(self):
        lot = self._create_lot(self.product_with_days, "LOT-1")
        generic_lot = self._create_lot(
            self.product_with_days, "NO-LOT", is_generic=True
        )
        generic_lot.action_archive()
        # without the module, nothing refused these dates
        generic_lot.flush()
        self.env.cr.execute(
            "UPDATE stock_production_lot SET expiration_date = now(), "
            "use_date = now(), removal_date = now(), alert_date = now() WHERE id = %s",
            (generic_lot.id,),
        )
        generic_lot.invalidate_cache()
        self.assertTrue(generic_lot.removal_date)
        post_init_hook(self.env.cr, self.env.registry)
        self._assert_no_dates(generic_lot)
        self.assertTrue(lot.removal_date)
