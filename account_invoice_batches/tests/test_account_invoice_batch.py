# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests import Form, tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestAccountInvoiceBatch(AccountTestInvoicingCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass(chart_template_ref="l10n_es.account_chart_template_pymes")
        cls.env.company.report_service_id = cls.env.ref("account.account_invoices")

    def test_process_batch_updates_the_sent_invoice_count(self):
        batch = self.env["account.invoice.batch"].create(
            {"date": "2026-01-15 10:00:00"}
        )
        invoice = self.env["account.move"].create(
            {
                "move_type": "out_invoice",
                "partner_id": self.partner_a.id,
                "invoice_date": "2026-01-15",
                "invoice_line_ids": [
                    (0, 0, {"product_id": self.product_a.id, "price_unit": 1000.0})
                ],
                "invoice_batch_id": batch.id,
                "invoice_batch_sending_method": "pdf",
            }
        )
        invoice.action_post()
        wizard = Form(
            self.env["account.invoice.batch.process"].with_context(
                active_model="account.invoice.batch", active_ids=batch.ids
            )
        ).save()
        # read after the form is saved: saving clears the cache, and only a
        # cached count can go stale
        self.assertEqual(batch.sent_invoice_count, 0)
        wizard.process_invoices()
        self.assertEqual(batch.sent_invoice_count, 1)
