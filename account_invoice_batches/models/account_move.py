# Copyright NuoBiT Solutions, S.L. (<https://www.nuobit.com>)
# Eric Antones <eantones@nuobit.com>
# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl)

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from .common import BATCH_SENDING_METHODS


class AccountMove(models.Model):
    _inherit = "account.move"

    invoice_batch_id = fields.Many2one(
        comodel_name="account.invoice.batch",
        ondelete="restrict",
        string="Invoice batch",
        tracking=True,
        copy=False,
    )
    invoice_batch_sending_method = fields.Selection(
        selection=BATCH_SENDING_METHODS,
        string="Sending method",
        tracking=True,
    )
    invoice_batch_email_partner_id = fields.Many2one(
        comodel_name="res.partner",
        domain="[('id', 'child_of', partner_id)]",
        ondelete="restrict",
        string="Contact",
        tracking=True,
    )

    @api.onchange("partner_id", "company_id")
    def _onchange_partner_id(self):
        res = super(AccountMove, self)._onchange_partner_id()
        if self.partner_id.invoice_batch_sending_method:
            self.invoice_batch_sending_method = (
                self.partner_id.invoice_batch_sending_method
            )
        if self.partner_id.invoice_batch_email_partner_id:
            self.invoice_batch_email_partner_id = (
                self.partner_id.invoice_batch_email_partner_id
            )
        return res

    def _get_invoice_batch_email_error(self):
        self.ensure_one()
        contact = self.invoice_batch_email_partner_id
        if contact:
            if contact.email:
                error = None
            else:
                error = _(
                    "Invoice %(invoice)s cannot be sent by e-mail: its invoice "
                    'batch contact "%(contact)s" has no e-mail address.',
                    invoice=self.display_name,
                    contact=contact.display_name,
                )
        else:
            error = _(
                "Invoice %(invoice)s cannot be sent by e-mail: "
                "it has no invoice batch contact.",
                invoice=self.display_name,
            )
        return error

    def _invoice_batch_send_email(self, template):
        self.ensure_one()
        if not self.is_move_sent:
            # A job runs with English in its context: the error takes the
            # language of the user who queued the job, whom the job runs as.
            error = self.with_context(
                lang=self.env.user.lang
            )._get_invoice_batch_email_error()
            if error is not None:
                raise UserError(error)
            self.with_context(lang=self.partner_id.lang).message_post_with_template(
                template.id,
                message_type="comment",
                composition_mode="mass_mail",
            )
            self.is_move_sent = True
