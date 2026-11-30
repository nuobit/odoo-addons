# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


class TestAccountInvoiceBatchesCommon(AccountTestInvoicingCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass(chart_template_ref="l10n_es.account_chart_template_pymes")
        cls.template = cls.env["mail.template"].create(
            {
                "name": "Invoice batch e-mail",
                "model_id": cls.env.ref("account.model_account_move").id,
                "email_from": "billing@example.com",
                "partner_to": "${object.invoice_batch_email_partner_id.id}",
                "subject": "Invoice ${object.name}",
                "body_html": "<p>Please find your invoice attached.</p>",
            }
        )
        cls.env.company.invoice_batch_sending_email_template_id = cls.template
        cls.customer = cls.env["res.partner"].create(
            {"name": "Customer", "is_company": True}
        )
        cls.contact = cls.env["res.partner"].create(
            {
                "name": "Contact",
                "parent_id": cls.customer.id,
                "email": "contact@example.com",
            }
        )
        cls.contact_without_email = cls.env["res.partner"].create(
            {"name": "Contact without e-mail", "parent_id": cls.customer.id}
        )
        cls.batch = cls.env["account.invoice.batch"].create(
            {"date": "2026-01-15 10:00:00", "name": "Batch"}
        )

    @classmethod
    def _create_invoice(cls, contact, sending_method="email", post=True):
        invoice = cls.init_invoice(
            "out_invoice",
            partner=cls.customer,
            invoice_date=fields.Date.from_string("2026-01-15"),
            products=cls.product_a,
        )
        invoice.write(
            {
                "invoice_batch_id": cls.batch.id,
                "invoice_batch_sending_method": sending_method,
                "invoice_batch_email_partner_id": contact.id,
            }
        )
        if post:
            invoice.action_post()
        return invoice
