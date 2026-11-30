# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.exceptions import UserError
from odoo.tests import Form, tagged

from odoo.addons.mail.tests.common import MockEmail
from odoo.addons.queue_job.job import Job
from odoo.addons.queue_job.tests.common import trap_jobs

from .common import TestAccountInvoiceBatchesCommon


@tagged("post_install", "-at_install")
class TestAccountInvoiceBatchProcess(TestAccountInvoiceBatchesCommon, MockEmail):
    def test_process_batch_sends_the_invoice_to_its_contact(self):
        invoice = self._create_invoice(self.contact)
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

    def test_process_batch_queues_the_email_job_on_the_invoice(self):
        invoice = self._create_invoice(self.contact)
        with trap_jobs() as trap:
            wizard = Form(
                self.env["account.invoice.batch.process"].with_context(
                    active_model="account.invoice.batch", active_ids=self.batch.ids
                )
            ).save()
            wizard.process_invoices()
            trap.assert_enqueued_job(
                invoice._invoice_batch_send_email,
                args=(self.template,),
                properties={
                    "description": "Send invoice INV/2026/01/0001 by batch e-mail"
                },
            )
            self.assertEqual(trap.enqueued_jobs[0].channel, "root.invoice_batches")

    def test_process_selected_invoices_queues_their_email_job(self):
        invoice = self._create_invoice(self.contact)
        self._create_invoice(self.contact)
        with trap_jobs() as trap:
            # from the invoice list, only the selected invoices are processed
            wizard = Form(
                self.env["account.invoice.batch.process"].with_context(
                    active_model="account.move", active_ids=invoice.ids
                )
            ).save()
            wizard.process_invoices()
            trap.assert_jobs_count(1)
            trap.assert_enqueued_job(
                invoice._invoice_batch_send_email, args=(self.template,)
            )

    def test_unticked_email_queues_no_job(self):
        self._create_invoice(self.contact)
        with trap_jobs() as trap:
            wizard_form = Form(
                self.env["account.invoice.batch.process"].with_context(
                    active_model="account.invoice.batch", active_ids=self.batch.ids
                )
            )
            wizard_form.invoice_batch_sending_email = False
            wizard_form.save().process_invoices()
            trap.assert_jobs_count(0)

    def test_batch_processed_twice_sends_the_invoice_once(self):
        invoice = self._create_invoice(self.contact)
        with trap_jobs() as trap:
            first_wizard = Form(
                self.env["account.invoice.batch.process"].with_context(
                    active_model="account.invoice.batch", active_ids=self.batch.ids
                )
            ).save()
            first_wizard.process_invoices()
            # processed again before the jobs have run
            second_wizard = Form(
                self.env["account.invoice.batch.process"].with_context(
                    active_model="account.invoice.batch", active_ids=self.batch.ids
                )
            ).save()
            second_wizard.process_invoices()
            trap.assert_jobs_count(2)
            with self.mock_mail_gateway():
                trap.perform_enqueued_jobs()
        self.assertEqual(len(self._new_mails), 1)
        self.assertTrue(invoice.is_move_sent)

    def test_email_keeps_the_wizard_template_the_author_and_the_attachments(self):
        invoice_template = self.env["mail.template"].create(
            {
                "name": "Invoice batch e-mail with the invoice",
                "model_id": self.env.ref("account.model_account_move").id,
                "email_from": "invoicing@example.com",
                "partner_to": "${object.invoice_batch_email_partner_id.id}",
                "subject": "Your invoice ${object.name}",
                "body_html": "<p>Your invoice is attached.</p>",
                "report_template": self.env.ref("account.account_invoices").id,
                "report_name": "${object.name.replace('/', '_')}",
            }
        )
        self._create_invoice(self.contact)
        with trap_jobs() as trap:
            wizard_form = Form(
                self.env["account.invoice.batch.process"].with_context(
                    active_model="account.invoice.batch", active_ids=self.batch.ids
                )
            )
            # not the company's default template
            wizard_form.invoice_batch_sending_email_template_id = invoice_template
            wizard_form.save().process_invoices()
            with self.mock_mail_gateway():
                trap.perform_enqueued_jobs()
        # in tests, Odoo renders reports as HTML
        self.assertSentEmail(
            "invoicing@example.com",
            [self.contact],
            subject="Your invoice INV/2026/01/0001",
            attachments_info=[{"name": "INV_2026_01_0001.html"}],
        )
        self.assertEqual(self._new_mails.author_id, self.env.user.partner_id)

    def test_pdf_invoices_are_printed_and_marked_sent(self):
        report = self.env.ref("account.account_invoices")
        self.env.company.write(
            {
                "report_service_id": report.id,
                # without a layout, an administrator gets the layout wizard instead
                "external_report_layout_id": self.env.ref(
                    "web.external_layout_standard"
                ).id,
            }
        )
        invoice = self._create_invoice(self.contact, sending_method="pdf")
        with trap_jobs() as trap:
            wizard = Form(
                self.env["account.invoice.batch.process"].with_context(
                    active_model="account.invoice.batch", active_ids=self.batch.ids
                )
            ).save()
            action = wizard.process_invoices()
            trap.assert_jobs_count(0)
        self.assertEqual(action["report_name"], report.report_name)
        self.assertEqual(action["context"]["active_ids"], invoice.ids)
        self.assertTrue(invoice.is_move_sent)

    def test_facturae_invoices_queue_their_job(self):
        invoice = self._create_invoice(self.contact, sending_method="signedfacturae")
        with trap_jobs() as trap:
            wizard = Form(
                self.env["account.invoice.batch.process"].with_context(
                    active_model="account.invoice.batch", active_ids=self.batch.ids
                )
            ).save()
            wizard.process_invoices()
            trap.assert_jobs_count(1)
            trap.assert_enqueued_job(wizard.send_facturae, args=(invoice.id,))

    def test_contact_without_email_fails_the_job(self):
        self._create_invoice(self.contact_without_email)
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
        self._create_invoice(self.env["res.partner"])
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
        invoice = self._create_invoice(self.contact_without_email)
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
        invoice = self._create_invoice(self.contact_without_email)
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

    def test_job_queued_by_the_previous_version_still_sends(self):
        invoice = self._create_invoice(self.contact)
        wizard = Form(
            self.env["account.invoice.batch.process"].with_context(
                active_model="account.invoice.batch", active_ids=self.batch.ids
            )
        ).save()
        # the previous version queued the e-mail job on the wizard
        old_job = wizard.with_delay().send_email(invoice.id)
        with self.mock_mail_gateway():
            Job.load(self.env, old_job.uuid).perform()
        self.assertSentEmail("billing@example.com", [self.contact])
        self.assertTrue(invoice.is_move_sent)

    def test_job_fails_in_the_language_of_the_user_who_processed_the_batch(self):
        self.env["res.lang"]._activate_lang("es_ES")
        self.env.ref("base.module_account_invoice_batches")._update_translations(
            ["es_ES"]
        )
        self.env.user.lang = "es_ES"
        self._create_invoice(self.contact_without_email)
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
        # the job runner loads a job with English in its context
        runner_env = self.env(context=dict(self.env.context, lang="en_US"))
        with self.assertRaises(UserError) as error:
            Job.load(runner_env, stored_job.uuid).perform()
        self.assertEqual(
            error.exception.args[0],
            "La factura INV/2026/01/0001 no se puede enviar por e-mail: su contacto "
            'de lote de facturación "Customer, Contact without e-mail" no tiene '
            "dirección de e-mail.",
        )

    def test_wizard_warns_of_invoices_whose_contact_has_no_email(self):
        self._create_invoice(self.contact)
        self._create_invoice(self.contact_without_email)
        self._create_invoice(self.env["res.partner"])
        self._create_invoice(self.contact_without_email, sending_method="pdf")
        sent_invoice = self._create_invoice(self.contact_without_email)
        sent_invoice.is_move_sent = True
        wizard_form = Form(
            self.env["account.invoice.batch.process"].with_context(
                active_model="account.invoice.batch", active_ids=self.batch.ids
            )
        )
        self.assertEqual(
            wizard_form.invoice_batch_without_email,
            "The following invoices will not be sent by e-mail, because their "
            "invoice batch contact is empty or has no e-mail address:\n"
            "INV/2026/01/0003 — no contact\n"
            "INV/2026/01/0002 — Customer, Contact without e-mail",
        )

    def test_messages_name_a_draft_invoice_by_its_display_name(self):
        # an invoice posted first, so that the draft gets no number
        self._create_invoice(self.contact)
        draft = self._create_invoice(self.contact_without_email, post=False)
        self.assertEqual(draft.name, "/")
        draft_name = f"Draft Invoice (* {draft.id})"
        # a draft is reached from the invoice list only
        wizard_form = Form(
            self.env["account.invoice.batch.process"].with_context(
                active_model="account.move", active_ids=draft.ids
            )
        )
        self.assertEqual(
            wizard_form.invoice_batch_without_email,
            "The following invoices will not be sent by e-mail, because their "
            "invoice batch contact is empty or has no e-mail address:\n"
            f"{draft_name} — Customer, Contact without e-mail",
        )
        with trap_jobs() as trap:
            wizard_form.save().process_invoices()
            trap.assert_enqueued_job(
                draft._invoice_batch_send_email,
                args=(self.template,),
                properties={
                    "description": f"Send invoice {draft_name} by batch e-mail"
                },
            )
            with self.assertRaises(UserError) as error:
                trap.perform_enqueued_jobs()
        self.assertEqual(
            error.exception.args[0],
            f"Invoice {draft_name} cannot be sent by e-mail: its invoice batch "
            'contact "Customer, Contact without e-mail" has no e-mail address.',
        )

    def test_job_names_a_draft_invoice_without_contact_by_its_display_name(self):
        # an invoice posted first, so that the draft gets no number
        self._create_invoice(self.contact)
        draft = self._create_invoice(self.env["res.partner"], post=False)
        self.assertEqual(draft.name, "/")
        with trap_jobs() as trap:
            wizard = Form(
                self.env["account.invoice.batch.process"].with_context(
                    active_model="account.move", active_ids=draft.ids
                )
            ).save()
            wizard.process_invoices()
            with self.assertRaises(UserError) as error:
                trap.perform_enqueued_jobs()
        self.assertEqual(
            error.exception.args[0],
            f"Invoice Draft Invoice (* {draft.id}) cannot be sent by e-mail: it has "
            "no invoice batch contact.",
        )

    def test_unticking_email_removes_the_warning(self):
        self._create_invoice(self.contact_without_email)
        wizard_form = Form(
            self.env["account.invoice.batch.process"].with_context(
                active_model="account.invoice.batch", active_ids=self.batch.ids
            )
        )
        self.assertTrue(wizard_form.invoice_batch_without_email)
        wizard_form.invoice_batch_sending_email = False
        self.assertFalse(wizard_form.invoice_batch_without_email)
