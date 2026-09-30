# Copyright NuoBiT Solutions - Kilian Niubo <kniubo@nuobit.com>
# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl)

from odoo.addons.component.core import Component


class WooCommerceProductProductBatchDirectExporter(Component):
    """Export the WooCommerce Product product.

    For every Product product in the list, execute inmediately.
    """

    _name = "woocommerce.product.product.batch.direct.exporter"
    _inherit = "connector.extension.batch.direct.exporter"

    _apply_on = "woocommerce.product.product"


class WooCommerceProductProductBatchDelayedExporter(Component):
    """Export the WooCommerce Product Product.

    For every Product product in the list, a delayed job is created.
    """

    _name = "woocommerce.product.product.batch.delayed.exporter"
    _inherit = "connector.extension.batch.delayed.exporter"

    _apply_on = "woocommerce.product.product"


class WooCommerceProductProductExporter(Component):
    _name = "woocommerce.product.product.record.direct.exporter"
    _inherit = "woocommerce.record.direct.exporter"

    _apply_on = "woocommerce.product.product"

    def _has_to_skip(self, relation):
        # The batch selected the variant when it ran: its product unticked since,
        # it is not sent
        return (
            super()._has_to_skip(relation)
            or not relation.product_tmpl_id.woocommerce_enabled
        )

    def _export_dependencies(self, relation):
        # In the case of a woocommerce simple product
        # (Product template with one variant)
        # we need to export the dependencies of the product template because
        # it's the product template that will be exported instead of product product
        if relation.env.context.get("export_wo_acc_p"):
            self._export_dependency(
                relation.with_context(export_wo_acc_p=True).product_tmpl_id,
                "woocommerce.product.template",
            )
        else:
            self._export_dependency(
                relation.product_tmpl_id,
                "woocommerce.product.template",
                always=True,
            )
        for attr_line in relation.product_tmpl_id.attribute_line_ids:
            self._export_dependency(
                attr_line.attribute_id,
                "woocommerce.product.attribute",
            )
            for attr_value in attr_line.value_ids:
                self._export_dependency(
                    attr_value,
                    "woocommerce.product.attribute.value",
                )
        # TODO: Duplicated code?
        # for attribute_line in relation.attribute_line_ids:
        #     self._export_dependency(
        #         attribute_line.attribute_id,
        #         "woocommerce.product.attribute",
        #     )
        product_image_attachments = relation.with_context(
            include_main_product_image=self.backend_record.use_main_product_variant_image
        ).product_variant_image_attachment_ids
        if product_image_attachments and relation.product_tmpl_id.has_attributes:
            if self.backend_record.wordpress_backend_id:
                with self.backend_record.wordpress_backend_id.work_on(
                    "wordpress.ir.attachment"
                ) as work:
                    exporter = work.component(self._usage)
                    for image_attachment in product_image_attachments:
                        exporter._export_dependency(
                            image_attachment.attachment_id,
                            "wordpress.ir.attachment",
                        )
        if relation.product_document_attachment_ids:
            if self.backend_record.wordpress_backend_id:
                with self.backend_record.wordpress_backend_id.work_on(
                    "wordpress.ir.attachment"
                ) as work:
                    exporter = work.component(self._usage)
                    for attachment in relation.product_document_attachment_ids:
                        exporter._export_dependency(
                            attachment.attachment_id,
                            "wordpress.ir.attachment",
                        )
