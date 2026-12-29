# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from datetime import timedelta

from lxml import html

from odoo import fields
from odoo.tests.common import Form, TransactionCase, new_test_user
from odoo.tools import email_split
from odoo.tools.safe_eval import safe_eval


class TestMgmtsystemAuditExternalAuditor(TransactionCase):
    def setUp(self):
        super().setUp()
        self.partner_model = self.env["res.partner"]
        # a quality manager who cannot create contacts
        self.manager = new_test_user(
            self.env,
            login="manager_test",
            email="manager_test@example.com",
            groups="base.group_user,mgmtsystem.group_mgmtsystem_manager",
        )
        self.auditor = new_test_user(
            self.env,
            login="auditor_test",
            name="Internal Auditor",
            email="auditor_test@example.com",
        )
        self.auditee = new_test_user(
            self.env,
            login="auditee_test",
            name="Internal Auditee",
            email="auditee_test@example.com",
        )
        self.certification_body = self.partner_model.create(
            {"name": "Certification Body", "is_company": True}
        )
        self.external = self.partner_model.create(
            {
                "name": "Jane Doe",
                "email": "jane.doe@example.com",
                "parent_id": self.certification_body.id,
            }
        )
        self.audit = self.env["mgmtsystem.audit"].create(
            {
                "name": "Annual Audit",
                "user_id": self.manager.id,
                "auditor_user_ids": [(6, 0, self.auditor.ids)],
                "auditee_user_ids": [(6, 0, self.auditee.ids)],
                "auditor_partner_ids": [(6, 0, self.external.ids)],
            }
        )

    def _search_offered_contacts(self):
        # as the client does to fill the dialog of the list
        field = self.audit.fields_get(["auditor_partner_ids"])["auditor_partner_ids"]
        return self.partner_model.search(safe_eval(field["domain"]))

    def _get_printed_lists(self, report_xmlid):
        # the lines of each bulleted list in the body of the report
        content = self.env.ref(report_xmlid)._render_qweb_html(self.audit.ids)[0]
        return [
            [line.text_content().strip() for line in bulleted_list.iter("li")]
            for bulleted_list in html.fromstring(content).xpath(
                "//div[@class='page']//ul"
            )
        ]

    def test_contacts_without_active_user_are_offered(self):
        former_employee = new_test_user(self.env, login="former_employee_test")
        former_employee.action_archive()
        offered = self._search_offered_contacts()
        self.assertIn(self.external, offered)
        self.assertIn(self.certification_body, offered)
        self.assertIn(former_employee.partner_id, offered)

    def test_contacts_of_active_users_are_not_offered(self):
        portal_user = new_test_user(
            self.env, login="portal_test", groups="base.group_portal"
        )
        # a former employee who later signs up in the portal
        former_employee = new_test_user(self.env, login="former_employee_test")
        former_employee.action_archive()
        new_test_user(
            self.env,
            login="former_employee_portal_test",
            groups="base.group_portal",
            partner_id=former_employee.partner_id.id,
        )
        offered = self._search_offered_contacts()
        self.assertNotIn(self.auditor.partner_id, offered)
        self.assertNotIn(portal_user.partner_id, offered)
        self.assertNotIn(former_employee.partner_id, offered)

    def test_manager_adds_external_auditor(self):
        # the rights of the manager are not checked on what is in the cache
        self.audit.invalidate_cache()
        audit_form = Form(self.audit.with_user(self.manager))
        audit_form.auditor_partner_ids.add(self.certification_body)
        audit_form.save()
        self.assertEqual(
            self.audit.auditor_partner_ids, self.external + self.certification_body
        )

    def test_closed_audit_keeps_external_auditors_readonly(self):
        audit = self.audit.with_user(self.manager)
        audit.button_close()
        audit_form = Form(audit)
        with self.assertRaisesRegex(
            AssertionError, "auditor_partner_ids is not editable"
        ):
            audit_form.auditor_partner_ids.add(self.certification_body)

    def test_external_auditor_who_becomes_a_user_stays(self):
        new_test_user(self.env, login="external_test", partner_id=self.external.id)
        self.audit.invalidate_cache()
        self.assertEqual(self.audit.auditor_partner_ids, self.external)

    def test_audit_report_prints_external_auditors(self):
        # after the auditors, the improvement opportunities and the nonconformities
        self.assertEqual(
            self._get_printed_lists("mgmtsystem_audit.audit_report_mgmtsystem_audit"),
            [["Internal Auditor", "Certification Body, Jane Doe"], [], []],
        )

    def test_verification_report_prints_external_auditors(self):
        self.assertEqual(
            self._get_printed_lists(
                "mgmtsystem_audit.verification_report_mgmtsystem_audit"
            ),
            [
                ["Internal Auditor", "Certification Body, Jane Doe"],
                ["Internal Auditee"],
            ],
        )

    def test_automatic_mails_go_only_to_users(self):
        rules = self.env.ref("mgmtsystem_audit.rule_set_prepare_to_audit")
        rules += self.env.ref("mgmtsystem_audit.rule_set_send_verification_list")
        # both rules are due, also in a database where they have already run
        rules.last_run = False
        self.audit.date = fields.Datetime.now() - timedelta(days=30)
        self.env["base.automation"]._check()
        mails = self.env["mail.mail"].search(
            [("model", "=", "mgmtsystem.audit"), ("res_id", "=", self.audit.id)]
        )
        self.assertEqual(
            {mail.subject: email_split(mail.email_to) for mail in mails},
            {
                'Prepare to Audit: "Annual Audit"': ["auditor_test@example.com"],
                'Send Verification List: "Annual Audit"': [
                    "auditor_test@example.com",
                    "auditee_test@example.com",
                    "manager_test@example.com",
                ],
            },
        )
        self.assertFalse(mails.recipient_ids)
