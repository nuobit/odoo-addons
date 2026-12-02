# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.exceptions import UserError
from odoo.tests import Form, tagged

from odoo.addons.account_invoice_batches.tests.common import (
    TestAccountInvoiceBatchesCommon,
)
from odoo.addons.mail.tests.common import MockEmail
from odoo.addons.queue_job.job import Job
from odoo.addons.queue_job.tests.common import trap_jobs


@tagged("post_install", "-at_install")
class TestAccountInvoiceBatchProcess(TestAccountInvoiceBatchesCommon, MockEmail):
    def test_process_batch_sends_the_invoice_to_its_contact(self):
        invoice = self._create_invoice(self.contact, sending_method="emailattachments")
        with trap_jobs() as trap:
            wizard = Form(
                self.env["account.invoice.batch.process"].with_context(
                    active_model="account.invoice.batch", active_ids=self.batch.ids
                )
            ).save()
            wizard.process_invoices()
            trap.assert_jobs_count(1)
            with self.mock_mail_gateway():
                trap.perform_enqueued_jobs()
        self.assertSentEmail("billing@example.com", [self.contact])
        self.assertTrue(invoice.is_move_sent)

    def test_contact_without_email_fails_the_job(self):
        self._create_invoice(
            self.contact_without_email, sending_method="emailattachments"
        )
        with trap_jobs() as trap:
            wizard = Form(
                self.env["account.invoice.batch.process"].with_context(
                    active_model="account.invoice.batch", active_ids=self.batch.ids
                )
            ).save()
            wizard.process_invoices()
            trap.assert_jobs_count(1)
            with self.mock_mail_gateway(), self.assertRaises(UserError) as error:
                trap.perform_enqueued_jobs()
        self.assertEqual(
            error.exception.args[0],
            "Invoice INV/2026/01/0001 cannot be sent by e-mail: its invoice batch "
            'contact "Customer, Contact without e-mail" has no e-mail address.',
        )
        self.assertFalse(self._new_mails)

    def test_invoice_without_contact_fails_the_job(self):
        self._create_invoice(self.env["res.partner"], sending_method="emailattachments")
        with trap_jobs() as trap:
            wizard = Form(
                self.env["account.invoice.batch.process"].with_context(
                    active_model="account.invoice.batch", active_ids=self.batch.ids
                )
            ).save()
            wizard.process_invoices()
            trap.assert_jobs_count(1)
            with self.mock_mail_gateway(), self.assertRaises(UserError) as error:
                trap.perform_enqueued_jobs()
        self.assertEqual(
            error.exception.args[0],
            "Invoice INV/2026/01/0001 cannot be sent by e-mail: it has no invoice "
            "batch contact.",
        )
        self.assertFalse(self._new_mails)

    def test_requeued_job_sends_once_the_contact_has_an_email(self):
        invoice = self._create_invoice(
            self.contact_without_email, sending_method="emailattachments"
        )
        wizard = Form(
            self.env["account.invoice.batch.process"].with_context(
                active_model="account.invoice.batch", active_ids=self.batch.ids
            )
        ).save()
        wizard.process_invoices()
        stored_job = self.env["queue.job"].search(
            [("method_name", "=", "_invoice_batch_send_email")]
        )
        self.assertEqual(len(stored_job), 1)
        job = Job.load(self.env, stored_job.uuid)
        with self.assertRaises(UserError):
            job.perform()
        # as the job runner does with a job that fails
        job.set_failed()
        job.store()
        self.contact_without_email.email = "late.contact@example.com"
        stored_job.requeue()
        # the autovacuum deletes old wizards, so a requeued job outlives its wizard
        wizard.unlink()
        with self.mock_mail_gateway():
            Job.load(self.env, stored_job.uuid).perform()
        self.assertSentEmail("billing@example.com", [self.contact_without_email])
        self.assertTrue(invoice.is_move_sent)

    def test_job_related_record_is_its_invoice(self):
        invoice = self._create_invoice(
            self.contact_without_email, sending_method="emailattachments"
        )
        wizard = Form(
            self.env["account.invoice.batch.process"].with_context(
                active_model="account.invoice.batch", active_ids=self.batch.ids
            )
        ).save()
        wizard.process_invoices()
        stored_job = self.env["queue.job"].search(
            [("method_name", "=", "_invoice_batch_send_email")]
        )
        self.assertEqual(len(stored_job), 1)
        action = stored_job.open_related_action()
        self.assertEqual(action["res_model"], "account.move")
        self.assertEqual(action["res_id"], invoice.id)

    def test_unticking_email_attach_documents_removes_the_warning(self):
        self._create_invoice(
            self.contact_without_email, sending_method="emailattachments"
        )
        wizard_form = Form(
            self.env["account.invoice.batch.process"].with_context(
                active_model="account.invoice.batch", active_ids=self.batch.ids
            )
        )
        self.assertEqual(
            wizard_form.invoice_batch_without_email,
            "The following invoices will not be sent by e-mail, because their "
            "invoice batch contact is empty or has no e-mail address:\n"
            "INV/2026/01/0001 — Customer, Contact without e-mail",
        )
        wizard_form.invoice_batch_sending_email_attachments = False
        self.assertFalse(wizard_form.invoice_batch_without_email)
