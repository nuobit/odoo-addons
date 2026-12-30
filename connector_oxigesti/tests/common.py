# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import datetime
from unittest.mock import patch

from odoo.tests.common import SavepointCase

from ..components.adapter import GenericAdapter


class OxigestiCase(SavepointCase):
    """A backend whose Oxigesti is a set of tables in memory.

    ``self.oxigesti`` holds the rows of each table under the name of the adapter
    that reads and writes it. No query runs, so nothing connects to a server.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # the tests check English messages
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.warehouse = cls.env["stock.warehouse"].create(
            {"name": "Oxigesti Warehouse", "code": "OXI"}
        )
        cls.warehouse.out_type_id.write(
            {"use_create_lots": True, "use_existing_lots": True}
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
                "warehouse_id": cls.warehouse.id,
                "lang_id": cls.env.ref("base.lang_en").id,
                "tz": "UTC",
                "generic_lot_name": "NO-LOT",
            }
        )
        cls.category = cls.env["product.category"].create({"name": "Masks"})
        cls.env["res.partner"].create(
            {
                "name": "Oxigesti customer",
                "ref": "MUT01",
                "company_id": cls.env.company.id,
                "customer_rank": 1,
            }
        )

    def setUp(self):
        super().setUp()
        self.oxigesti = {
            "oxigesti.res.partner.adapter": [
                {
                    "Codigo_Mutua": 1,
                    "Nombre_Mutua": "Oxigesti customer",
                    "Codigo_Cliente_Logic": "MUT01",
                }
            ]
        }

        def find(adapter, filters):
            rows = self.oxigesti.setdefault(adapter._name, [])
            for field, operator, value in filters or []:
                self.assertEqual(operator, "=")
                rows = [row for row in rows if row[field] == value]
            return rows

        def _exec_query(adapter, filters=None, fields=None, as_dict=True):
            return [dict(row) for row in find(adapter, filters)]

        def create(adapter, values):
            rows = find(adapter, None)
            row = dict(values)
            if adapter._id == ("Id",):  # a number that Oxigesti gives by itself
                row["Id"] = len(rows) + 1
            rows.append(row)
            return tuple(row[field] for field in adapter._id)

        def write(adapter, _id, values):
            filters = [(field, "=", value) for field, value in zip(adapter._id, _id)]
            rows = find(adapter, filters)
            self.assertEqual(len(rows), 1)
            rows[0].update(values)
            return len(rows)

        for method in (_exec_query, create, write):
            patcher = patch.object(GenericAdapter, method.__name__, method)
            patcher.start()
            self.addCleanup(patcher.stop)

    def _create_product(self, default_code, **values):
        return self.env["product.product"].create(
            {
                "name": default_code,
                "default_code": default_code,
                "type": "product",
                "tracking": "lot",
                "categ_id": self.category.id,
                "company_id": self.env.company.id,
                **values,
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

    def _import_service(self, *lines):
        """Import a service and return its order.

        Each line is a product and the lot that Oxigesti sends, empty when nobody
        gave one. The service has one unit of each.
        """
        number = 990000001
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
                "CodigoArticulo": product.default_code,
                "Partida": lot_name,
                "Cantidad": 1,
            }
            for product, lot_name in lines
        ]
        self.env["oxigesti.sale.order"].import_record(self.backend, (number,))
        return self.env["sale.order"].search([("service_number", "=", number)])

    def _get_exported_lots(self):
        """The product and the name of each lot that Oxigesti has received."""
        rows = self.oxigesti.get("oxigesti.stock.production.lot.adapter", [])
        return {(row["CodigoArticulo"], row["Lote"]) for row in rows}
