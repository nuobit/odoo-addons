# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo_test_helper import FakeModelLoader

from odoo.exceptions import ValidationError
from odoo.tests import Form, SavepointCase, tagged


@tagged("post_install", "-at_install")
class TestStockPicking(SavepointCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        warehouse = cls.env["stock.warehouse"].create(
            {"name": "Relocation Warehouse", "code": "RELOC"}
        )
        cls.relocation_type = cls.env["stock.picking.type"].create(
            {
                "name": "Relocations",
                "code": "internal",
                "sequence_code": "RELOC",
                "warehouse_id": warehouse.id,
                "is_regularization": True,
            }
        )
        cls.shelf_1 = cls.env["stock.location"].create(
            {"name": "Shelf 1", "location_id": warehouse.lot_stock_id.id}
        )
        cls.shelf_2 = cls.env["stock.location"].create(
            {"name": "Shelf 2", "location_id": warehouse.lot_stock_id.id}
        )
        cls.product = cls.env["product.product"].create(
            {"name": "Cylinder", "type": "product", "tracking": "serial"}
        )
        cls.serial_number = cls.env["stock.production.lot"].create(
            {
                "name": "SN-1",
                "product_id": cls.product.id,
                "company_id": cls.env.company.id,
            }
        )
        cls.env["stock.quant"]._update_available_quantity(
            cls.product, cls.shelf_2, 1, lot_id=cls.serial_number
        )
        cls.delivery = cls.env["stock.picking"].create(
            {
                "picking_type_id": warehouse.out_type_id.id,
                "location_id": warehouse.lot_stock_id.id,
                "location_dest_id": cls.env.ref("stock.stock_location_customers").id,
                "move_lines": [
                    (
                        0,
                        0,
                        {
                            "name": cls.product.name,
                            "product_id": cls.product.id,
                            "product_uom": cls.product.uom_id.id,
                            "product_uom_qty": 1,
                        },
                    )
                ],
            }
        )
        cls.delivery.action_confirm()
        # What the barcode reader leaves when the serial number is scanned in shelf 1.
        # The reader is not used here: other modules change what it does with a barcode
        cls.env["stock.move.line"].create(
            {
                "picking_id": cls.delivery.id,
                "move_id": cls.delivery.move_lines.id,
                "product_id": cls.product.id,
                "product_uom_id": cls.product.uom_id.id,
                "qty_done": 1,
                "lot_id": cls.serial_number.id,
                "location_id": cls.shelf_1.id,
                "location_dest_id": cls.delivery.location_dest_id.id,
                "barcode_relocation_scanned": True,
            }
        )

    def _get_relocations(self):
        return self.env["stock.picking"].search(
            [("picking_type_id", "=", self.relocation_type.id)]
        )

    def test_serial_number_found_in_another_location_is_relocated(self):
        self.delivery.button_validate()

        relocations = self._get_relocations()
        self.assertEqual(relocations.mapped("state"), ["done"])
        self.assertEqual(relocations.move_line_ids.lot_id, self.serial_number)
        self.assertEqual(relocations.move_line_ids.location_id, self.shelf_2)
        self.assertEqual(relocations.move_line_ids.location_dest_id, self.shelf_1)
        self.assertEqual(self.delivery.state, "done")

    def test_expired_serial_number_is_relocated_once(self):
        if "product_expiry" not in self.env["ir.module.module"]._installed():
            self.skipTest("product_expiry is not installed")
        self.product.use_expiration_date = True
        self.serial_number.expiration_date = "2020-01-31 12:00:00"

        action = self.delivery.button_validate()

        self.assertEqual(self._get_relocations().mapped("state"), ["done"])
        self.assertEqual(action["res_model"], "expiry.picking.confirmation")
        self.assertNotEqual(self.delivery.state, "done")

        Form(
            self.env["expiry.picking.confirmation"].with_context(action["context"])
        ).save().process()

        self.assertEqual(self._get_relocations().mapped("state"), ["done"])
        self.assertEqual(self.delivery.state, "done")

    def test_relocation_left_undone_stops_the_transfer(self):
        loader = FakeModelLoader(self.env, self.__module__)
        loader.backup_registry()
        self.addCleanup(loader.restore_registry)
        from .fake_models import StockPicking

        loader.update_registry((StockPicking,))

        with self.assertRaisesRegex(
            ValidationError, "SN-1 could not be moved"
        ), self.env.cr.savepoint():
            self.delivery.button_validate()
