# Copyright NuoBiT Solutions - Kilian Niubo <kniubo@nuobit.com>
# Copyright 2025 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl)
from odoo import _
from odoo.exceptions import ValidationError

from odoo.addons.component.core import Component


class WooCommerceSaleOrderBatchDirectImporter(Component):
    """Import the WooCommerce Sale Order.

    For every Sale Order in the list, execute inmediately.
    """

    _name = "woocommerce.sale.order.batch.direct.importer"
    _inherit = "connector.extension.generic.batch.direct.importer"

    _apply_on = "woocommerce.sale.order"


class WooCommerceSaleOrderBatchDelayedImporter(Component):
    """Import the WooCommerce Sale Order.

    For every Sale Order in the list, a delayed job is created.
    """

    _name = "woocommerce.sale.order.batch.delayed.importer"
    _inherit = "connector.extension.generic.batch.delayed.importer"

    _apply_on = "woocommerce.sale.order"


class WooCommerceSaleOrderImporter(Component):
    _name = "woocommerce.sale.order.record.direct.importer"
    _inherit = "woocommerce.record.direct.importer"

    _apply_on = "woocommerce.sale.order"

    def _create_partner_parent(self, values):
        """Create the customer of an order with ``values``, the ones its import
        mapper gives it."""
        return self.env["res.partner"].create(values)

    def _import_dependencies(self, external_data, sync_date):
        # Products first: linking a product by its SKU commits, so every line is
        # checked before any of them is linked, and an order refused by that
        # check links none. The contacts come after those links, so that an
        # order failing afterwards leaves none.
        # We have done this so that a product can be linked with external id or sku
        #  without having to call the export dependency and thus avoid the write.
        #  Could we do it another way?
        new_links = {}
        products = external_data["products"]
        for product in products:
            if product["type"] == "simple":
                model = "product.template"
                if product["id"] == 0:
                    raise ValidationError(
                        _(
                            "The product '%s' in the order has been deleted on WooCommerce. "
                            "This order cannot be imported."
                        )
                        % product["name"]
                    )
            else:
                model = "product.product"
                if product["id"] == 0 and product["parent_id"] == 0:
                    raise ValidationError(
                        _(
                            "The product '%s' in the order has been deleted on WooCommerce. "
                            "This order cannot be imported."
                        )
                        % product["name"]
                    )

            binder = self.binder_for("woocommerce." + model)
            external_id = binder.dict2id(product, in_field=False)
            if not binder.to_internal(external_id):
                if not product.get("sku"):
                    raise ValidationError(_("Product not found on Odoo"))
                relation = self.env[model].search(
                    [("default_code", "=", product["sku"])]
                )
                if not relation:
                    raise ValidationError(
                        _("Product with sku %s not found on Odoo") % product["sku"]
                    )
                if len(relation) > 1:
                    raise ValidationError(
                        _("More than one product found with sku %s") % product["sku"]
                    )
                # A product on several lines is linked once
                new_links[model, tuple(external_id)] = (binder, product, relation)
        for binder, product, relation in new_links.values():
            binder.bind_export(product, relation)
        # Customer: both addresses hang from it, and a buyer Odoo does not have
        # gets a new one. A shop order always has a billing block.
        binder = self.binder_for("woocommerce.res.partner")
        billing = external_data["billing"]
        billing_id = binder.dict2id(billing, in_field=False)
        # A bound billing block gives its customer: the contact its address
        # hangs from, or the address itself when it hangs from none
        address = binder.to_internal(billing_id, unwrap=True)
        customer_record = self.component(
            usage="import.mapper", model_name="woocommerce.res.partner"
        ).map_record(external_data["customer"])
        known_customer = (
            address.parent_id
            or address
            or binder._to_record_from_external_key(customer_record)
        )
        if known_customer:
            customer = known_customer
        else:
            # Two jobs that import at the same time the first orders of a new
            # buyer would create a customer each. Writing the backend's row lets
            # the first one create it; the second one fails with a serialization
            # error, which queue_job retries, and its retry finds the customer.
            # In SQL, so that the row is written now and the error is not logged.
            self.env.cr.execute(
                "UPDATE woocommerce_backend SET write_date = write_date WHERE id = %s",
                (self.backend_record.id,),
                log_exceptions=False,
            )
            customer = self._create_partner_parent(
                customer_record.values(for_create=True)
            )
        billing["parent"] = customer.id
        self._import_dependency(
            billing_id,
            "woocommerce.res.partner",
            sync_date,
            external_data=billing,
        )
        shipping = external_data.get("shipping")
        if shipping:
            shipping["parent"] = billing["parent"]
            self._import_dependency(
                binder.dict2id(shipping, in_field=False),
                "woocommerce.res.partner",
                sync_date,
                external_data=shipping,
            )
        if not known_customer:
            # Odoo selects a fiscal position for each document, never for a
            # contact: a new customer gets the one Odoo selects for its orders,
            # now that its addresses exist
            customer.property_account_position_id = self.env[
                "account.fiscal.position"
            ].get_fiscal_position(
                customer.id, customer.address_get(["delivery"])["delivery"]
            )

    def _after_import(self, binding):
        sale_order = self.binder_for().unwrap_binding(binding)
        if sale_order.state == "draft" and binding.woocommerce_status == "processing":
            sale_order.action_confirm()

    def _must_skip(self, binding):
        """Return True if the binding must be skipped."""
        res = super()._must_skip(binding)
        if binding:
            return _(
                "The Order %s is already imported "
                "-> Update not allowed"
                % self.binder_for().unwrap_binding(binding).display_name
            )
        return res

    def run(self, external_id, sync_date, external_data=None, external_fields=None):
        # An order already in Odoo is never updated: it is skipped before its
        # dependencies are imported, which would create contacts and link
        # products for nothing
        skip = self._must_skip(self.binder_for().to_internal(external_id))
        if skip:
            return skip
        return super().run(
            external_id,
            sync_date,
            external_data=external_data,
            external_fields=external_fields,
        )


class WooCommerceSaleOrderChunkDirectImporter(Component):
    """Import the Woocommerce Orders.

    For every order in the list, import it directly.
    """

    _name = "woocommerce.sale.order.chunk.direct.importer"
    _inherit = "connector.extension.generic.chunk.direct.importer"

    _apply_on = "woocommerce.sale.order"


class WooCommerceSaleOrderChunkDelayedImporter(Component):
    """Import the Woocommerce Orders.

    For every order in the list, a delayed job is created.
    """

    _name = "woocommerce.sale.order.chunk.delayed.importer"
    _inherit = "connector.extension.generic.chunk.delayed.importer"

    _apply_on = "woocommerce.sale.order"
