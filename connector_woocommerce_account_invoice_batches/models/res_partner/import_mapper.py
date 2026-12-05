# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.addons.component.core import Component
from odoo.addons.connector.components.mapper import mapping, only_create


class WooCommerceResPartnerImportMapper(Component):
    _inherit = "woocommerce.res.partner.import.mapper"

    # An invoice is sent as the invoice batch sending method of the contact it
    # is addressed to says, so a delivery address keeps Odoo's. So does a
    # contact without an e-mail (an order made in the shop's administration may
    # come without one): a batch sent by e-mail marks its invoices as sent,
    # while no e-mail can reach it. A contact the binder adopts is only
    # updated, so it keeps its own.
    @only_create
    @mapping
    def invoice_batch_sending_method(self, record):
        method = self.backend_record.invoice_batch_sending_method
        return (
            {"invoice_batch_sending_method": method}
            if method and record["type"] != "shipping" and record["email"]
            else {}
        )
