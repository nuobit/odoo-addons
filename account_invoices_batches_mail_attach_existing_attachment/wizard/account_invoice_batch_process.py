# Copyright NuoBiT Solutions - Frank Cespedes <fcespedes@nuobit.com>
# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl)

import logging

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class AccountInvoiceBatchProcess(models.TransientModel):
    _inherit = "account.invoice.batch.process"

    invoice_batch_sending_email_attachments = fields.Boolean(
        string="E-mail (Attach documents)", default=True
    )

    def _get_invoice_batch_email_sending_methods(self):
        sending_methods = super()._get_invoice_batch_email_sending_methods()
        if self.invoice_batch_sending_email_attachments:
            sending_methods.append("emailattachments")
        return sending_methods

    @api.depends("invoice_batch_sending_email_attachments")
    def _compute_invoice_batch_without_email(self):
        super()._compute_invoice_batch_without_email()
