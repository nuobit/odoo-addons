# Copyright NuoBiT Solutions, S.L. (<https://www.nuobit.com>)
# Eric Antones <eantones@nuobit.com>
# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl)

import base64
import logging

from odoo import _, api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class AccountInvoiceBatchProcess(models.TransientModel):
    _name = "account.invoice.batch.process"
    _description = "Account Invoice Batch Process"

    @property
    def company_id(self):
        context = self.env.context or {}
        model = context.get("active_model")
        active_ids = context.get("active_ids")

        active_objects = self.env[model].browse(active_ids)
        company = active_objects.mapped("company_id")

        if model not in ("account.invoice.batch", "account.move"):
            raise UserError(_("Unexpected model '%s'" % model))

        if len(company) > 1:
            raise UserError(
                _(
                    "More than one company found. The data selected must be of the same company"
                )
            )

        return company

    invoice_batch_sending_pdf = fields.Boolean(string="PDF", default=True)
    invoice_batch_sending_email = fields.Boolean(string="E-mail", default=True)
    invoice_batch_sending_email_template_id = fields.Many2one(
        string="E-mail template",
        comodel_name="mail.template",
        domain=[("model_id", "=", "account.move")],
        default=lambda self: self.company_id.invoice_batch_sending_email_template_id,
    )
    invoice_batch_sending_signedfacturae = fields.Boolean(
        string="Factura-e signed", default=True
    )
    invoice_batch_sending_unsignedfacturae = fields.Boolean(
        string="Factura-e unsigned", default=True
    )
    invoice_batch_without_email = fields.Text(
        string="Invoices that will not be sent by e-mail",
        compute="_compute_invoice_batch_without_email",
    )

    def _get_invoice_batch_email_sending_methods(self):
        self.ensure_one()
        return ["email"] if self.invoice_batch_sending_email else []

    def _get_invoice_batch_invoices(self):
        context = self.env.context
        model = context.get("active_model")
        if model == "account.invoice.batch":
            invoices = (
                self.env[model]
                .browse(context.get("active_ids"))
                .mapped("unsent_invoice_ids")
            )
        elif model == "account.move":
            invoices = (
                self.env[model]
                .browse(context.get("active_ids"))
                .filtered(lambda x: x.invoice_batch_id and not x.is_move_sent)
            )
        else:
            invoices = self.env["account.move"]
        return invoices

    @api.depends("invoice_batch_sending_email")
    def _compute_invoice_batch_without_email(self):
        for wizard in self:
            email_sending_methods = wizard._get_invoice_batch_email_sending_methods()
            invoices = wizard._get_invoice_batch_invoices().filtered(
                lambda x: x.invoice_batch_sending_method in email_sending_methods
                and x._get_invoice_batch_email_error() is not None
            )
            if invoices:
                heading = _(
                    "The following invoices will not be sent by e-mail, because "
                    "their invoice batch contact is empty or has no e-mail address:"
                )
                lines = [
                    "%s — %s"
                    % (
                        invoice.display_name,
                        invoice.invoice_batch_email_partner_id.display_name
                        if invoice.invoice_batch_email_partner_id
                        else _("no contact"),
                    )
                    for invoice in invoices
                ]
                wizard.invoice_batch_without_email = "\n".join([heading] + lines)
            else:
                wizard.invoice_batch_without_email = False

    def send_facturae(self, move_id):
        inv = self.env["account.move"].browse(move_id)
        if not inv.is_move_sent:
            self = self.with_context(lang=inv.partner_id.lang)
            if inv.invoice_batch_sending_method == "signedfacturae":
                move_file = self.env.ref(
                    "l10n_es_facturae.report_facturae_signed"
                )._render(inv.ids)[0]
                file_name = (_("facturae") + "_" + inv.name + ".xsig").replace("/", "-")
            else:
                move_file = self.env.ref("l10n_es_facturae.report_facturae")._render(
                    inv.ids
                )[0]
                file_name = (_("facturae") + "_" + inv.name + ".xml").replace("/", "-")

            file = base64.b64encode(move_file)
            self.env["ir.attachment"].create(
                {
                    "name": file_name,
                    "datas": file,
                    "res_model": "account.move",
                    "res_id": inv.id,
                    "mimetype": "application/xml",
                }
            )
            inv.is_move_sent = True

    # The e-mail jobs queued before the job moved to the invoice still call
    # this method: it can go once none of them is left.
    def send_email(self, move_id):
        self.env["account.move"].browse(move_id)._invoice_batch_send_email(
            self.invoice_batch_sending_email_template_id
        )

    def prepare_invoices(self, invoices):
        self.ensure_one()

        # facturae
        sending_facturae = list(
            filter(
                None,
                [
                    self.invoice_batch_sending_signedfacturae
                    and "signedfacturae"
                    or None,
                    self.invoice_batch_sending_unsignedfacturae
                    and "unsignedfacturae"
                    or None,
                ],
            )
        )
        if sending_facturae:
            for inv in invoices.filtered(
                lambda x: x.invoice_batch_sending_method in sending_facturae
                and not x.is_move_sent
            ):
                self.with_delay().send_facturae(inv.id)

        # email
        email_sending_methods = self._get_invoice_batch_email_sending_methods()
        for inv in invoices.filtered(
            lambda x: x.invoice_batch_sending_method in email_sending_methods
            and not x.is_move_sent
        ):
            inv.with_delay(
                description=_(
                    "Send invoice %(invoice)s by batch e-mail",
                    invoice=inv.display_name,
                )
            )._invoice_batch_send_email(self.invoice_batch_sending_email_template_id)

        # pdf
        if self.invoice_batch_sending_pdf:
            return invoices.filtered(lambda x: x.invoice_batch_sending_method == "pdf")

        return self.env["account.move"]

    def process_invoices(self):
        self.ensure_one()
        context = dict(self.env.context or {})
        model = context.get("active_model")

        active_objects = self.env[model].browse(context.get("active_ids"))
        if model == "account.invoice.batch":
            if not active_objects.mapped("unsent_invoice_ids"):
                raise UserError(_("There's no invoices to process"))
        elif model == "account.move":
            if not active_objects:
                raise UserError(_("There's no invoices to process"))
        else:
            raise UserError(_("Unexpected model '%s'" % model))
        invoices_pdf = self.prepare_invoices(self._get_invoice_batch_invoices())

        if invoices_pdf:
            if not self.company_id.report_service_id:
                raise UserError(_("There's no report defined on invoice company"))
            report_action = self.company_id.report_service_id.report_action(
                invoices_pdf
            )
            invoices_pdf.write({"is_move_sent": True})
            return report_action
