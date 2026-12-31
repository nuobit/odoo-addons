# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import json

from odoo_test_helper import FakeModelLoader

from odoo.tests import HttpCase, new_test_user, tagged
from odoo.tools import mute_logger


@tagged("post_install", "-at_install")
class TestStockOperationService(HttpCase):
    def setUp(self):
        super().setUp()
        self.password = "stock_rest_test"
        self.api_user = new_test_user(
            self.env,
            login="stock_rest_test_user",
            password=self.password,
            groups="stock.group_stock_user",
            context={"no_reset_password": True},
            lang="en_US",
        )
        self.env.ref("stock.picking_type_out").use_in_rest_operations = True
        self.stock_location = self.env.ref("stock.stock_location_stock")
        self.stock_location.code = "REST-STOCK"
        self.env.ref("stock.stock_location_customers").code = "REST-CUSTOMERS"
        self.product = self.env["product.product"].create(
            {"name": "REST Mask", "type": "product", "tracking": "lot"}
        )
        self.lot = self.env["stock.production.lot"].create(
            {
                "name": "REST-LOT",
                "product_id": self.product.id,
                "company_id": self.env.company.id,
            }
        )
        self.env["stock.quant"]._update_available_quantity(
            self.product, self.stock_location, 5, lot_id=self.lot
        )

    def _post_operation(self, quantity, **values):
        self.authenticate(self.api_user.login, self.password)
        operation = {
            "source": "REST-STOCK",
            "destination": "REST-CUSTOMERS",
            "service_num": "SERVICE-1",
            "products": [
                {
                    "id": self.product.id,
                    "quantity": quantity,
                    "lot_id": self.lot.id,
                }
            ],
        }
        operation.update(values)
        return self.url_open(
            "/api/v2/operations",
            data=json.dumps(operation),
            headers={"Content-Type": "application/json"},
        )

    def test_operations_endpoint_moves_the_stock(self):
        response = self._post_operation(quantity=2)

        self.assertEqual(response.status_code, 200, response.text)
        picking = self.env["stock.picking"].browse(response.json()["picking_id"])
        self.assertEqual(picking.state, "done")
        self.assertEqual(self.product.qty_available, 3)

    def test_operations_endpoint_moves_an_expired_lot(self):
        if "product_expiry" not in self.env["ir.module.module"]._installed():
            self.skipTest("product_expiry is not installed")
        self.product.use_expiration_date = True
        self.lot.expiration_date = "2020-01-31 12:00:00"

        response = self._post_operation(quantity=2)

        self.assertEqual(response.status_code, 200, response.text)
        picking = self.env["stock.picking"].browse(response.json()["picking_id"])
        self.assertEqual(picking.state, "done")
        self.assertEqual(self.product.qty_available, 3)

    def test_operations_endpoint_does_not_validate_when_asked_not_to(self):
        response = self._post_operation(quantity=2, validate=False)

        self.assertEqual(response.status_code, 200, response.text)
        picking = self.env["stock.picking"].browse(response.json()["picking_id"])
        self.assertEqual(picking.state, "draft")
        self.assertEqual(self.product.qty_available, 5)

    @mute_logger("odoo.addons.base_rest.http")
    def test_operations_endpoint_refuses_a_transfer_left_undone(self):
        loader = FakeModelLoader(self.env, self.__module__)
        loader.backup_registry()
        self.addCleanup(loader.restore_registry)
        from .fake_models import StockPicking

        loader.update_registry((StockPicking,))

        response = self._post_operation(quantity=2)

        self.assertEqual(response.status_code, 400, response.text)
        self.assertIn("SERVICE-1", response.json()["description"])
        self.assertFalse(
            self.env["stock.picking"].search([("partner_ref", "=", "SERVICE-1")])
        )
        self.assertEqual(self.product.qty_available, 5)
