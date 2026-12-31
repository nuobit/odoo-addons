# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import datetime
from unittest.mock import patch

from odoo_test_helper import FakeModelLoader

from odoo.exceptions import ValidationError
from odoo.tests import SavepointCase, tagged

from ..components.adapter import GenericAdapter


@tagged("post_install", "-at_install")
class TestSaleOrderImport(SavepointCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # the error is checked in English
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        warehouse = cls.env["stock.warehouse"].create(
            {"name": "Oxigesti Warehouse", "code": "OXI"}
        )
        cls.backend = cls.env["oxigesti.backend"].create(
            {
                "name": "Oxigesti in memory",
                "server": "127.0.0.1",
                "port": 1,
                "database": "irrelevant",
                "schema": "dbo",
                "username": "irrelevant",
                "password": "test-password",
                "company_id": cls.env.company.id,
                "warehouse_id": warehouse.id,
                "lang_id": cls.env.ref("base.lang_en").id,
                "tz": "UTC",
            }
        )
        cls.env["res.partner"].create(
            {
                "name": "Oxigesti customer",
                "ref": "MUT01",
                "company_id": cls.env.company.id,
            }
        )
        category = cls.env["product.category"].create({"name": "Masks"})
        cls.product = cls.env["product.product"].create(
            {
                "name": "Mask",
                "default_code": "MASK",
                "type": "product",
                "tracking": "lot",
                "categ_id": category.id,
                "company_id": cls.env.company.id,
            }
        )
        cls.lot = cls.env["stock.production.lot"].create(
            {
                "name": "LOT-1",
                "product_id": cls.product.id,
                "company_id": cls.env.company.id,
            }
        )

    def setUp(self):
        super().setUp()
        # The tables of Oxigesti, by the name of the adapter that reads and writes
        # each one. No query runs, so nothing connects to a server
        self.oxigesti = {
            "oxigesti.res.partner.adapter": [
                {
                    "Codigo_Mutua": 1,
                    "Nombre_Mutua": "Oxigesti customer",
                    "Codigo_Cliente_Logic": "MUT01",
                }
            ]
        }

        def _exec_query(adapter, filters=None, fields=None, as_dict=True):
            rows = self.oxigesti.setdefault(adapter._name, [])
            for field, operator, value in filters or []:
                self.assertEqual(operator, "=")
                rows = [row for row in rows if row[field] == value]
            return [dict(row) for row in rows]

        def create(adapter, values):
            rows = self.oxigesti.setdefault(adapter._name, [])
            row = dict(values)
            if adapter._id == ("Id",):  # a number that Oxigesti gives by itself
                row["Id"] = len(rows) + 1
            rows.append(row)
            return tuple(row[field] for field in adapter._id)

        for method in (_exec_query, create):
            patcher = patch.object(GenericAdapter, method.__name__, method)
            patcher.start()
            self.addCleanup(patcher.stop)

    def _import_service(self, number):
        """Import a service with one unit of the lot and return its order."""
        self.oxigesti["oxigesti.sale.order.adapter"] = [
            {
                "Codigo_Servicio": number,
                "Codigo_Mutua": 1,
                "Fecha_Servicio": datetime.datetime(2026, 1, 15, 9, 0),
                "Referencia_de_la_Mutua": None,
                "Fecha_Modifica": datetime.datetime(2026, 1, 15, 9, 0),
                "Odoo_Numero_Albaran": None,
            }
        ]
        self.oxigesti["oxigesti.sale.order.line.adapter"] = [
            {
                "Codigo_Servicio": number,
                "CodigoArticulo": "MASK",
                "Partida": "LOT-1",
                "Cantidad": 1,
            }
        ]
        self.env["oxigesti.sale.order"].import_record(self.backend, (number,))
        return self.env["sale.order"].search([("service_number", "=", number)])

    def test_imported_service_is_delivered(self):
        order = self._import_service(990000001)

        self.assertEqual(order.state, "done")
        self.assertEqual(order.picking_ids.mapped("state"), ["done"])
        self.assertEqual(order.picking_ids.move_line_ids.lot_id, self.lot)

    def test_imported_service_with_an_expired_lot_is_delivered(self):
        if "product_expiry" not in self.env["ir.module.module"]._installed():
            self.skipTest("product_expiry is not installed")
        self.product.use_expiration_date = True
        self.lot.expiration_date = "2020-01-31 12:00:00"

        order = self._import_service(990000001)

        self.assertEqual(order.state, "done")
        self.assertEqual(order.picking_ids.mapped("state"), ["done"])
        self.assertEqual(order.picking_ids.move_line_ids.lot_id, self.lot)

    def test_delivery_left_undone_stops_the_import(self):
        loader = FakeModelLoader(self.env, self.__module__)
        loader.backup_registry()
        self.addCleanup(loader.restore_registry)
        from .fake_models import StockPicking

        loader.update_registry((StockPicking,))

        with self.assertRaisesRegex(
            ValidationError, "delivery of service 990000001 could not be validated"
        ), self.env.cr.savepoint():
            self._import_service(990000001)
