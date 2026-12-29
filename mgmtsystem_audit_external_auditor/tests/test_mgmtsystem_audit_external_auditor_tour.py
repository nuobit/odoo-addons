# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields
from odoo.tests import HttpCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestMgmtsystemAuditExternalAuditorTour(HttpCase):
    def test_manager_adds_external_auditor_in_the_browser(self):
        # a quality manager who can create contacts, though not from an audit
        manager = new_test_user(
            self.env,
            login="manager_test",
            password="manager_test",
            name="Audit Manager",
            email="manager_test@example.com",
            groups="base.group_user,base.group_partner_manager,"
            "mgmtsystem.group_mgmtsystem_manager",
            # the tour looks for English labels
            lang="en_US",
        )
        certification_body = self.env["res.partner"].create(
            {"name": "Certification Body", "is_company": True}
        )
        external = self.env["res.partner"].create(
            {"name": "Jane Doe", "parent_id": certification_body.id}
        )
        audit = self.env["mgmtsystem.audit"].create(
            {
                "name": "Annual Audit",
                "user_id": manager.id,
                # the calendar opens on the current period
                "date": fields.Datetime.now(),
            }
        )
        action = self.env.ref("mgmtsystem_audit.open_mgmtsystem_audit_list")
        self.start_tour(
            "/web#action=%d&id=%d&model=mgmtsystem.audit&view_type=form"
            % (action.id, audit.id),
            "mgmtsystem_audit_external_auditor_tour",
            login="manager_test",
            timeout=120,
        )
        self.assertEqual(audit.auditor_partner_ids, external)
