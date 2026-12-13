# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from unittest.mock import patch

from odoo.addons.connector_extension_woocommerce.components.adapter import (
    ConnectorExtensionWooCommerceAdapterCRUD,
)
from odoo.addons.queue_job.job import Job

from .common import WooCommerceCase


class TestUntickedProductExport(WooCommerceCase):
    """A product unticked after an export's batch selected it is not sent when
    its own export job runs: the batch selects the products when it runs, so
    the job reads the WooCommerce check again."""

    def _queue_export(self, binding_model, product):
        """Run the export batch of ``binding_model`` on ``product`` alone and
        return the export job it queues for it."""
        domain = self.env[binding_model]._get_base_domain() + [("id", "=", product.id)]
        job = self._new_job(
            binding_model,
            "export_record",
            lambda: self.env[binding_model].export_batch(self.backend, domain=domain),
        )
        return Job.load(self.env, job.uuid)

    def _perform_through_the_shop(self, job):
        """Perform ``job`` and return the shop's create and update requests.

        The shop finds nothing it is asked for and answers each create with
        the next shop id, 4001 first."""
        requests = []

        def shop(op, resource, *args, **kwargs):
            if op == "get":
                return []
            requests.append((op, resource))
            return {**kwargs["data"], "id": 4000 + len(requests)}

        # Stop only at the external API boundary, which every WooCommerce adapter
        # shares; run the real exporters of the product and its dependencies
        with patch.object(
            ConnectorExtensionWooCommerceAdapterCRUD, "_exec", side_effect=shop
        ):
            job.perform()
        return requests

    def test_product_unticked_after_its_batch_is_not_sent(self):
        template = self._create_template("Product unticked before its export")
        template.write({"default_code": "WC-UNTICKED", "taxes_id": [(5, 0, 0)]})
        job = self._queue_export("woocommerce.product.template", template)
        template.woocommerce_enabled = False
        requests = self._perform_through_the_shop(job)
        self.assertEqual(requests, [])
        self.assertFalse(template.woocommerce_bind_ids)
        self.assertEqual(job.result, "Nothing to export")

    def test_variant_of_a_product_unticked_after_its_batch_is_not_sent(self):
        attribute = self.env["product.attribute"].create({"name": "Size"})
        value = self.env["product.attribute.value"].create(
            {"name": "Small", "attribute_id": attribute.id}
        )
        template = self._create_template("Variable product unticked before its export")
        template.write(
            {
                "taxes_id": [(5, 0, 0)],
                "attribute_line_ids": [
                    (
                        0,
                        0,
                        {
                            "attribute_id": attribute.id,
                            "value_ids": [(6, 0, value.ids)],
                        },
                    ),
                ],
            }
        )
        variant = self._variant(template, "Small")
        variant.default_code = "WC-UNTICKED-SMALL"
        job = self._queue_export("woocommerce.product.product", variant)
        template.woocommerce_enabled = False
        requests = self._perform_through_the_shop(job)
        self.assertEqual(requests, [])
        self.assertFalse(template.woocommerce_bind_ids)
        self.assertFalse(variant.woocommerce_bind_ids)
        self.assertEqual(job.result, "Nothing to export")
