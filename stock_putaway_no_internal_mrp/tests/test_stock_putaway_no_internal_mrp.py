# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests import Form, tagged

from odoo.addons.base.tests.common import BaseCommon


# post_install: the products created here need the defaults of every installed
# module, and on an update at_install tests run before the modules loaded later
@tagged("post_install", "-at_install")
class TestStockPutawayNoInternalMrp(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.write(
            {"groups_id": [(4, cls.env.ref("stock.group_stock_multi_locations").id)]}
        )
        cls.warehouse = cls.env["stock.warehouse"].create(
            {"name": "Putaway Warehouse", "code": "PWH"}
        )
        cls.stock_location = cls.warehouse.lot_stock_id
        cls.shelf_location = cls.env["stock.location"].create(
            {"name": "Shelf", "location_id": cls.stock_location.id}
        )
        cls.category = cls.env["product.category"].create({"name": "Putaway"})
        cls.product = cls.env["product.product"].create(
            {
                "name": "Putaway Product",
                "is_storable": True,
                "categ_id": cls.category.id,
            }
        )
        cls.putaway_rule = cls.env["stock.putaway.rule"].create(
            {
                "category_id": cls.category.id,
                "location_in_id": cls.stock_location.id,
                "location_out_id": cls.shelf_location.id,
                "exclude_internal_operations": True,
            }
        )

    def test_production_mark_done(self):
        mo_form = Form(self.env["mrp.production"])
        mo_form.picking_type_id = self.warehouse.manu_type_id
        mo_form.product_id = self.product
        mo_form.product_qty = 1
        mo = mo_form.save()
        mo.action_confirm()
        mo_form = Form(mo)
        mo_form.qty_producing = 1
        mo = mo_form.save()
        mo.button_mark_done()
        self.assertEqual(
            mo.move_finished_ids.move_line_ids.location_dest_id, self.stock_location
        )

    def test_production_mark_done_rule_not_excluding(self):
        self.putaway_rule.exclude_internal_operations = False
        mo_form = Form(self.env["mrp.production"])
        mo_form.picking_type_id = self.warehouse.manu_type_id
        mo_form.product_id = self.product
        mo_form.product_qty = 1
        mo = mo_form.save()
        mo.action_confirm()
        mo_form = Form(mo)
        mo_form.qty_producing = 1
        mo = mo_form.save()
        mo.button_mark_done()
        self.assertEqual(
            mo.move_finished_ids.move_line_ids.location_dest_id, self.shelf_location
        )

    def test_production_mark_done_byproduct(self):
        byproduct = self.env["product.product"].create(
            {
                "name": "Putaway Byproduct",
                "is_storable": True,
                "categ_id": self.category.id,
            }
        )
        bom = self.env["mrp.bom"].create(
            {
                "product_tmpl_id": self.product.product_tmpl_id.id,
                "product_qty": 1,
                "byproduct_ids": [
                    (0, 0, {"product_id": byproduct.id, "product_qty": 1})
                ],
            }
        )
        mo_form = Form(self.env["mrp.production"])
        mo_form.picking_type_id = self.warehouse.manu_type_id
        mo_form.product_id = self.product
        mo_form.bom_id = bom
        mo_form.product_qty = 1
        mo = mo_form.save()
        mo.action_confirm()
        mo_form = Form(mo)
        mo_form.qty_producing = 1
        mo = mo_form.save()
        mo.button_mark_done()
        self.assertEqual(
            mo.move_byproduct_ids.move_line_ids.location_dest_id, self.stock_location
        )
