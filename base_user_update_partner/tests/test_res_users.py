# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests import Form, new_test_user

from odoo.addons.base.tests.common import BaseCommon


class TestResUsers(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.old_contact = cls.env["res.partner"].create({"name": "Old contact"})
        cls.new_contact = cls.env["res.partner"].create({"name": "New contact"})
        cls.portal_user = cls.env["res.users"].create(
            {
                "login": "portal_test",
                "partner_id": cls.old_contact.id,
                "group_ids": [(6, 0, [cls.env.ref("base.group_portal").id])],
            }
        )
        cls.user_manager = new_test_user(
            cls.env,
            login="user_manager_test",
            groups="base.group_erp_manager,base.group_partner_manager",
        )
        cls.contact_manager = new_test_user(
            cls.env,
            login="contact_manager_test",
            groups="base.group_erp_manager,base.group_partner_manager,"
            "base_user_update_partner.group_user_update_partner",
        )

    def test_group_member_changes_the_contact(self):
        user = self.portal_user.with_user(self.contact_manager)
        self.env.invalidate_all()
        with self.debug_mode(), Form(user, view="base.view_users_form") as user_form:
            user_form.partner_id = self.new_contact
        self.assertEqual(self.portal_user.partner_id, self.new_contact)

    def test_contact_is_readonly_outside_the_group(self):
        user = self.portal_user.with_user(self.user_manager)
        self.env.invalidate_all()
        with self.debug_mode(), Form(user, view="base.view_users_form") as user_form:
            with self.assertRaisesRegex(AssertionError, "readonly field 'partner_id'"):
                user_form.partner_id = self.new_contact
        self.assertEqual(self.portal_user.partner_id, self.old_contact)

    def test_access_follows_new_contact(self):
        # With the same language and time zone on both contacts the form writes
        # neither; with another one it also writes lang or tz, which clear already
        contacts = self.old_contact + self.new_contact
        contacts.write({"lang": "en_US", "tz": "Europe/Madrid"})
        # A portal user reads its commercial partner and the contacts under it (rule
        # of the base module); each contact here stands alone
        portal_partners = self.env["res.partner"].with_user(self.portal_user)
        domain = [("id", "in", contacts.ids)]
        self.env.invalidate_all()
        # This first search caches the portal user's rules, on the old contact
        self.assertEqual(portal_partners.search(domain), self.old_contact)
        user = self.portal_user.with_user(self.contact_manager)
        self.env.invalidate_all()
        with self.debug_mode(), Form(user, view="base.view_users_form") as user_form:
            user_form.partner_id = self.new_contact
        self.env.invalidate_all()
        self.assertEqual(portal_partners.search(domain), self.new_contact)

    def test_access_follows_contact_changed_without_cache_clear(self):
        # A request still on the old contact can cache its rules again after the
        # save's clear; here the contact changes in SQL, with no clear at all
        contacts = self.old_contact + self.new_contact
        portal_partners = self.env["res.partner"].with_user(self.portal_user)
        domain = [("id", "in", contacts.ids)]
        self.env.invalidate_all()
        self.assertEqual(portal_partners.search(domain), self.old_contact)
        self.env.cr.execute(
            "UPDATE res_users SET partner_id = %s WHERE id = %s",
            [self.new_contact.id, self.portal_user.id],
        )
        self.env.invalidate_all()
        self.assertEqual(portal_partners.search(domain), self.new_contact)

    def test_rules_still_follow_the_allowed_companies(self):
        # Odoo's own key of the cached rules, the companies a request allows, stays:
        # each company's contact is read with that company only
        company_a = self.env["res.company"].create({"name": "Company A"})
        company_b = self.env["res.company"].create({"name": "Company B"})
        contact_a = self.env["res.partner"].create(
            {"name": "Contact A", "company_id": company_a.id}
        )
        contact_b = self.env["res.partner"].create(
            {"name": "Contact B", "company_id": company_b.id}
        )
        user = new_test_user(
            self.env,
            login="two_companies_test",
            company_id=company_a.id,
            company_ids=[(6, 0, (company_a + company_b).ids)],
        )
        partners = self.env["res.partner"].with_user(user)
        domain = [("id", "in", (contact_a + contact_b).ids)]
        self.env.invalidate_all()
        partners_a = partners.with_context(allowed_company_ids=company_a.ids)
        self.assertEqual(partners_a.search(domain), contact_a)
        partners_b = partners.with_context(allowed_company_ids=company_b.ids)
        self.assertEqual(partners_b.search(domain), contact_b)

    def test_time_zone_change_reaches_the_user_at_once(self):
        # Odoo's own fields still clear the caches: the contact joins them
        portal_user = self.portal_user.with_user(self.portal_user)
        self.portal_user.tz = "Europe/Madrid"
        self.assertEqual(portal_user.context_get()["tz"], "Europe/Madrid")
        self.portal_user.tz = "Europe/Paris"
        self.assertEqual(portal_user.context_get()["tz"], "Europe/Paris")

    def test_time_zone_follows_contact_written_alone(self):
        # The contact written alone, as an import or another module may do, still
        # gives the user the new contact's time zone at once
        paris_contact = self.env["res.partner"].create(
            {"name": "Paris contact", "tz": "Europe/Paris"}
        )
        portal_user = self.portal_user.with_user(self.portal_user)
        self.portal_user.tz = "Europe/Madrid"
        self.assertEqual(portal_user.context_get()["tz"], "Europe/Madrid")
        self.portal_user.write({"partner_id": paris_contact.id})
        self.assertEqual(portal_user.context_get()["tz"], "Europe/Paris")

    def test_deleted_user_still_searches_models_without_rules(self):
        # A user deleted in this transaction has no contact to read, nor any group; a
        # model with no rules whose access right names no group is still searched as
        # that user, as without this module
        self.env["ir.model.access"].create(
            {
                "name": "Countries for every user",
                "model_id": self.env.ref("base.model_res_country").id,
                "perm_read": True,
            }
        )
        user = new_test_user(self.env, login="deleted_test")
        user_id = user.id
        user.unlink()
        countries = self.env["res.country"].with_user(user_id)
        spain = self.env.ref("base.es")
        self.assertEqual(countries.search([("code", "=", "ES")]), spain)
