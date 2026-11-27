# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.addons.component.core import Component


class WooCommerceSaleOrderImporter(Component):
    _inherit = "woocommerce.sale.order.record.direct.importer"

    def _create_partner_parent(self, values):
        customer = super()._create_partner_parent(values)
        # A customer invoiced by e-mail, as the backend says, receives its own
        # invoices, the one value its import mapper cannot give, since it maps
        # before the customer exists
        if (
            self.backend_record.invoice_batch_sending_method == "email"
            and customer.invoice_batch_sending_method == "email"
        ):
            customer.invoice_batch_email_partner_id = customer
        return customer
