# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests.common import Form, TransactionCase, new_test_user


class TestResUsers(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.old_contact = cls.env["res.partner"].create(
            {"name": "Old contact", "lang": "en_US", "tz": "Europe/Madrid"}
        )
        cls.new_contact = cls.env["res.partner"].create(
            {"name": "New contact", "lang": "en_US", "tz": "Europe/Madrid"}
        )
        cls.portal_user = cls.env["res.users"].create(
            {
                "login": "portal_test",
                "partner_id": cls.old_contact.id,
                "groups_id": [(6, 0, [cls.env.ref("base.group_portal").id])],
            }
        )
        cls.contact_manager = new_test_user(
            cls.env,
            login="contact_manager_test",
            groups="base.group_erp_manager,base.group_partner_manager,"
            "base_user_update_partner.group_user_update_partner",
        )

    def test_access_follows_new_contact(self):
        # A portal user reads only its own contact (rule of the base module)
        contacts = self.old_contact + self.new_contact
        portal_partners = self.env["res.partner"].with_user(self.portal_user)
        domain = [("id", "in", contacts.ids)]
        self.assertEqual(portal_partners.search(domain), self.old_contact)
        user = self.portal_user.with_user(self.contact_manager)
        with self.debug_mode(), Form(user, view="base.view_users_form") as user_form:
            user_form.partner_id = self.new_contact
        self.assertEqual(portal_partners.search(domain), self.new_contact)

    def test_time_zone_change_reaches_the_user_at_once(self):
        # Odoo's own fields still clear the caches: the contact joins them
        portal_user = self.portal_user.with_user(self.portal_user)
        self.assertEqual(portal_user.context_get()["tz"], "Europe/Madrid")
        self.portal_user.tz = "Europe/Paris"
        self.assertEqual(portal_user.context_get()["tz"], "Europe/Paris")
