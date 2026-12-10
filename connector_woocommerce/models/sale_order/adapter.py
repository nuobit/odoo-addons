# Copyright NuoBiT Solutions - Kilian Niubo <kniubo@nuobit.com>
# Copyright 2025 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl)
from odoo import _
from odoo.exceptions import ValidationError

from odoo.addons.component.core import Component

from ....connector_extension.common.tools import list2hash


class WooCommerceSaleOrderAdapter(Component):
    _name = "woocommerce.sale.order.adapter"
    _inherit = "connector.woocommerce.adapter"

    _apply_on = "woocommerce.sale.order"

    def get_total_items(self, resource=None, domain=None):
        return super().get_total_items("orders", domain=domain)

    def _prepare_data(self, data):
        meta_data = self.prepare_meta_data(data)
        if meta_data:
            data["meta_data"] = meta_data

    def _get_hash_fields(self):
        return [
            "name",
            "address_1",
            "address_2",
            "city",
            "postcode",
            "email",
            "phone",
            "company",
            "state",
            "country",
        ]

    def _get_block_name(self, block):
        # The name a block's contact gets is the one its hash takes: both read
        # it from here. A block with no first and no last name has none
        names = [block["first_name"].strip(), block["last_name"].strip()]
        return " ".join(name for name in names if name) or None

    def _get_billing(self, value, hash_fields):
        if value.get("billing"):
            value["billing"]["type"] = "billing"
            value["billing"]["name"] = self._get_block_name(value["billing"])
            value["billing"]["hash"] = list2hash(
                value["billing"].get(x) for x in hash_fields
            )
            value["billing"]["customer_id"] = value["customer_id"]

    def _get_shipping(self, value, hash_fields):
        # WooCommerce's own test (WC_Order::has_shipping_address): an order has
        # a delivery address when its shipping block has a street. An order
        # without one (made in the shop's administration, or a cart of virtual
        # products) comes with every field of the block empty
        if value["shipping"]["address_1"] or value["shipping"]["address_2"]:
            value["shipping"]["type"] = "shipping"
            value["shipping"]["name"] = self._get_block_name(value["shipping"])
            value["shipping"]["hash"] = list2hash(
                value["shipping"].get(x) for x in hash_fields
            )
            value["shipping"]["customer_id"] = value["customer_id"]
        else:
            value["shipping"] = None

    def _get_customer(self, value):
        # The contact both addresses hang from: who the order is billed to
        return {
            **value["billing"],
            "type": "customer",
            "payment_method": value["payment_method"],
            "order_id": value["id"],
        }

    def _reorg_order_data(self, values):
        # reorganize data
        for value in values:
            hash_fields = self._get_hash_fields()
            self._get_billing(value, hash_fields)
            self._get_shipping(value, hash_fields)
            value["customer"] = self._get_customer(value)
            if not value.get("products"):
                value["products"] = []
            for item in value["line_items"]:
                item["order_id"] = value["id"]
                item["is_shipping"] = False
                if not float(item["subtotal"]):
                    item["discount"] = 0
                else:
                    item["discount"] = (
                        1 - float(item["total"]) / float(item["subtotal"])
                    ) * 100
                product = {
                    "id": item["variation_id"]
                    if item.get("variation_id")
                    else item["product_id"],
                    "sku": item["sku"],
                    "name": item["name"],
                    "type": "variation" if item.get("variation_id") else "simple",
                }
                if item.get("variation_id"):
                    product["parent_id"] = item["product_id"]
                value["products"].append(product)
            for shipping in value["shipping_lines"]:
                value["line_items"].append(
                    {
                        "order_id": value["id"],
                        "is_shipping": True,
                        "taxes": shipping["taxes"],
                        "total": shipping["total"],
                        "subtotal": shipping["total"],
                        "quantity": 1,
                        "id": shipping["id"],
                        "discount": 0,
                        "total_tax": shipping["total_tax"],
                    }
                )

    def read(self, external_id):  # pylint: disable=W8106
        external_id_values = self.binder_for().id2dict(external_id, in_field=False)
        url = "orders/%s" % (external_id_values["id"])
        res = self._exec("get", url, limit=1)
        self._reorg_order_data(res)
        if len(res) > 1:
            raise ValidationError(
                _("More than one order found with the same id: %s")
                % (external_id_values["id"])
            )
        return res[0]

    def search_read(self, domain=None, offset=0, limit=None):
        self._convert_format_domain(domain)
        res = self._exec("get", "orders", domain=domain, offset=offset, limit=limit)
        self._reorg_order_data(res)
        return res, len(res)

    def write(self, external_id, data):  # pylint: disable=W8106
        self._prepare_data(data)
        url_l = ["orders", str(external_id[0])]
        return self._exec("put", "/".join(url_l), data=data)

    def _get_search_fields(self):
        res = super()._get_search_fields()
        res += [
            "status",
            "after",
            "date_created_gmt",
            "modified_after",
            "modified_before",
        ]
        return res

    def _prepare_domain(self, domain):
        self._convert_format_domain(domain)
