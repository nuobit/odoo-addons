# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models

from odoo.addons.account_invoice_batches.models.common import BATCH_SENDING_METHODS


class WooCommerceBackend(models.Model):
    _inherit = "woocommerce.backend"

    invoice_batch_sending_method = fields.Selection(
        selection=BATCH_SENDING_METHODS,
        string="Invoice Batch Sending Method",
        help="The invoice batch sending method the import gives a new customer "
        "and each new invoice address that have an e-mail. When it is e-mail, "
        "each one is its own invoice batch contact.",
    )
