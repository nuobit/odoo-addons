# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields

from odoo.addons.component.core import Component, WorkContext
from odoo.addons.component.tests.common import (
    SavepointComponentCase,
    TransactionComponentRegistryCase,
)


class TestOtherConnector(TransactionComponentRegistryCase):
    def setUp(self):
        super().setUp()
        self._load_module_components("connector_veloconnect")

    def test_lines_from_a_function_are_mapped(self):
        def get_lines(mapper, record, model_name):
            return [{"Description": "Helmet"}, {"Description": "Gloves"}]

        class LineMapper(Component):
            _name = "line.mapper"
            _inherit = "base.import.mapper"
            _apply_on = "sale.order.line"

            direct = [("Description", "name")]

        class OrderMapper(Component):
            _name = "order.mapper"
            _inherit = "base.import.mapper"
            _apply_on = "sale.order"

            direct = [("Number", "client_order_ref")]
            children = [(get_lines, "order_line", "sale.order.line")]

            def _map_child(self, map_record, from_attr, to_attr, model_name):
                lines = from_attr(self, map_record.source, model_name)
                map_child = self._get_map_child_component(model_name)
                return map_child.get_items(
                    lines, map_record, to_attr, options=self.options
                )

        self._build_components(LineMapper, OrderMapper)
        work = WorkContext(
            model_name="sale.order",
            collection=self.collection,
            components_registry=self.comp_registry,
        )
        mapper = self.comp_registry["order.mapper"](work)
        self.assertEqual(
            mapper.map_record({"Number": "S1"}).values(),
            {
                "client_order_ref": "S1",
                "order_line": [
                    (0, 0, {"name": "Helmet"}),
                    (0, 0, {"name": "Gloves"}),
                ],
            },
        )


class TestProductImport(SavepointComponentCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.backend = cls.env["veloconnect.backend"].create(
            {
                "name": "Veloconnect",
                "company_id": cls.env.company.id,
                "partner_id": cls.env["res.partner"].create({"name": "Vendor"}).id,
                "buyer": "test-buyer",
                "password": "test-password",
                "product_uom_ids": [
                    (
                        0,
                        0,
                        {
                            "quantityunitcode": "PCE",
                            "uom_id": cls.env.ref("uom.product_uom_unit").id,
                        },
                    )
                ],
            }
        )

    def _import_product(self, *prices):
        """Import a product with the data that the adapter gives to its job.

        Each price is a minimum quantity and the price from that quantity.
        """
        self.env["veloconnect.product.template"].import_record(
            self.backend,
            "HELMET",
            fields.Datetime.now(),
            external_data={
                "SellersItemIdentificationID": "HELMET",
                "StandardItemIdentification": "2000000000015",
                "Description": "Helmet",
                "RecommendedRetailPrice": 50.0,
                "ManufacturersItemIdentificationID": None,
                "ManufacturersItemIdentificationName": None,
                "AvailabilityCode": "available",
                "AvailableQuantity": 5,
                "InformationURLPicture": None,
                "quantityUnitCode": "PCE",
                "Hash": "irrelevant",
                "items": [
                    {
                        "SellersItemIdentificationID": "HELMET",
                        "PriceAmount": price,
                        "amountCurrencyID": "EUR",
                        "BaseQuantity": 1,
                        "MinimumQuantity": min_qty,
                        "MinimumQuantityUnitCode": "PCE",
                    }
                    for min_qty, price in prices
                ],
            },
        )

    def test_second_import_replaces_the_vendor_prices(self):
        self._import_product((1, 30.0), (10, 28.0))
        self._import_product((1, 31.0), (5, 29.0))
        product = self.env["product.template"].search(
            [("barcode", "=", "2000000000015")]
        )
        self.assertEqual(
            [
                (line.min_qty, line.price)
                for line in product.seller_ids.sorted("min_qty")
            ],
            [(1, 31.0), (5, 29.0)],
        )
