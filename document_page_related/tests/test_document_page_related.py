# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from lxml import etree

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import Form, tagged
from odoo.tools.safe_eval import safe_eval

from odoo.addons.base.tests.common import BaseCommon


@tagged("post_install", "-at_install")
class TestDocumentPageRelated(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # the tests check English messages
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.page_model = cls.env["document.page"]
        cls.category = cls.page_model.create(
            {"name": "Test Category", "type": "category"}
        )
        cls.other_company = cls.env["res.company"].create({"name": "Other Company"})
        cls.editor = cls._create_user(
            "editor_test", "document_page.group_document_editor"
        )
        cls.reader = cls._create_user(
            "reader_test", "document_knowledge.group_document_user"
        )

    @classmethod
    def _create_user(cls, login, group):
        return cls.env["res.users"].create(
            {
                "name": login,
                "login": login,
                "email": f"{login}@example.com",
                "groups_id": [(6, 0, [cls.env.ref(group).id])],
            }
        )

    def _create_page(self, **vals):
        defaults = {
            "name": "Test Page",
            "type": "content",
            "parent_id": self.category.id,
            "content": "<p>Text</p>",
            "draft_name": "1.0",
            "draft_summary": "First version",
        }
        defaults.update(vals)
        return self.page_model.create(defaults)

    def _archive_page(self, page):
        # Archived below the ORM: modules installed in the same database may add
        # rules to archiving, and these tests only need an archived page
        self.env.flush_all()
        self.env.cr.execute(
            "UPDATE document_page SET active = FALSE WHERE id = %s", (page.id,)
        )
        page.invalidate_recordset(["active"])

    def _as_user(self, user, page):
        # each request of a user starts with nothing pending and an empty cache
        self.env.invalidate_all()
        return page.with_user(user)

    def _get_all_related_pages(self, page):
        # in the database: archived and hidden from the editor included
        self.env.invalidate_all()
        return page.sudo().with_context(active_test=False).related_page_ids

    def test_reader_sees_related_documents_tab_last_on_documents(self):
        # a tab that another module adds with the default priority, installed later
        self.env["ir.ui.view"].create(
            {
                "name": "document.page.form.inherit.later",
                "model": "document.page",
                "inherit_id": self.env.ref("document_page.view_wiki_form").id,
                "arch": """
                    <xpath expr="//notebook" position="inside">
                        <page name="later" string="Later" />
                    </xpath>
                """,
            }
        )
        arch = self.page_model.with_user(self.reader).get_view(view_type="form")["arch"]
        tabs = etree.fromstring(arch).xpath("//notebook/page")
        self.assertIn("later", [tab.get("name") for tab in tabs])
        self.assertEqual(tabs[-1].get("name"), "related_documents")
        # the tab shows on documents and hides on categories
        invisible = tabs[-1].get("invisible")
        law = self._create_page(name="Law")
        self.assertFalse(safe_eval(invisible, {"type": law.type}))
        self.assertTrue(safe_eval(invisible, {"type": self.category.type}))

    def test_dialog_to_add_lists_and_searches_as_the_documents_menu(self):
        arch = self.page_model.get_view(view_type="form")["arch"]
        field = etree.fromstring(arch).xpath("//field[@name='related_page_ids']")[0]
        # the dialog loads its views with the context of the field
        views = self.page_model.with_context(
            **safe_eval(field.get("context"))
        ).get_views([[False, "list"], [False, "search"]])["views"]
        self.assertEqual(
            views["list"]["id"], self.env.ref("document_page.view_wiki_tree").id
        )
        self.assertEqual(
            views["search"]["id"],
            self.env.ref("document_page.view_wiki_filter").id,
        )

    def test_arrow_opens_the_document_without_the_dialog_views(self):
        arch = self.page_model.get_view(view_type="form")["arch"]
        field = etree.fromstring(arch).xpath("//field[@name='related_page_ids']")[0]
        law = self._create_page(name="Law")
        # the web client calls the button of a line with the context of the field
        action = (
            self._as_user(self.editor, law)
            .with_context(**safe_eval(field.get("context")))
            .action_open_page()
        )
        self.assertFalse(
            [key for key in action["context"] if key.endswith("_view_ref")]
        )
        self.assertEqual(action["context"]["lang"], "en_US")

    def test_reader_reads_and_opens_but_does_not_edit(self):
        procedure = self._create_page(name="Procedure")
        law = self._create_page(name="Law")
        procedure.write({"related_page_ids": [(4, law.id)]})
        procedure_as_reader = self._as_user(self.reader, procedure)
        self.assertEqual(procedure_as_reader.related_page_ids, law)
        action = procedure_as_reader.related_page_ids.action_open_page()
        self.assertEqual(action["res_id"], law.id)
        with self.assertRaises(AccessError):
            procedure_as_reader.write({"related_page_ids": [(6, 0, [])]})

    def test_editor_adds_and_removes_related_document_in_the_form(self):
        procedure = self._create_page(name="Procedure")
        law = self._create_page(name="Law")
        with Form(self._as_user(self.editor, procedure)) as form:
            form.related_page_ids.add(law)
        self.assertEqual(procedure.related_page_ids, law)
        with Form(self._as_user(self.editor, procedure)) as form:
            form.related_page_ids.remove(law.id)
        self.assertFalse(procedure.related_page_ids)

    def test_editor_links_related_document_by_commands_written_as_lists(self):
        procedure = self._create_page(name="Procedure")
        law = self._create_page(name="Law")
        # the web client sends the commands as lists: JSON has no tuples
        self._as_user(self.editor, procedure).write(
            {"related_page_ids": [[6, 0, [law.id]]]}
        )
        self.assertEqual(procedure.related_page_ids, law)

    def test_editor_links_related_document_by_ids_as_text(self):
        procedure = self._create_page(name="Procedure")
        law = self._create_page(name="Law")
        # a client of the API may send the ids as text
        self._as_user(self.editor, procedure).write({"related_page_ids": [str(law.id)]})
        self.assertEqual(procedure.related_page_ids, law)

    def test_editor_adds_related_document_by_command_with_id_as_text(self):
        procedure = self._create_page(name="Procedure")
        law = self._create_page(name="Law")
        self._as_user(self.editor, procedure).write(
            {"related_page_ids": [(4, str(law.id))]}
        )
        self.assertEqual(procedure.related_page_ids, law)

    def test_related_document_does_not_list_the_documents_relating_it(self):
        procedure = self._create_page(name="Procedure")
        law = self._create_page(name="Law")
        procedure.write({"related_page_ids": [(4, law.id)]})
        self.assertFalse(self._as_user(self.editor, law).related_page_ids)

    def test_related_document_has_a_list_of_its_own(self):
        procedure = self._create_page(name="Procedure")
        law = self._create_page(name="Law")
        guide = self._create_page(name="Guide")
        procedure.write({"related_page_ids": [(4, law.id)]})
        self._as_user(self.editor, law).write(
            {"related_page_ids": [(6, 0, [procedure.id, guide.id])]}
        )
        self.assertEqual(law.related_page_ids, procedure | guide)
        self.assertEqual(procedure.related_page_ids, law)

    def test_editor_of_related_document_does_not_write_the_list_of_another(self):
        procedure = self._create_page(
            name="Procedure", company_id=self.other_company.id
        )
        law = self._create_page(name="Law")
        # the list is written only from the document it belongs to: there is no
        # field for the other side, which the rights on that document do not cover
        with self.assertRaises(ValueError):
            self._as_user(self.editor, law).write(
                {"related_from_page_ids": [(4, procedure.id)]}
            )
        self.assertFalse(self._get_all_related_pages(procedure))

    def test_list_offers_only_other_documents(self):
        procedure = self._create_page(name="Procedure")
        law = self._create_page(name="Law")
        domain = self.page_model.fields_get(["related_page_ids"])["related_page_ids"][
            "domain"
        ]
        offered = (procedure | law | self.category).filtered_domain(
            safe_eval(domain, {"id": procedure.id})
        )
        self.assertEqual(offered, law)

    def test_open_page_opens_the_document_form(self):
        law = self._create_page(name="Law")
        action = self._as_user(self.editor, law).action_open_page()
        self.assertEqual(action["type"], "ir.actions.act_window")
        self.assertEqual(action["res_model"], "document.page")
        self.assertEqual(action["res_id"], law.id)
        self.assertEqual(action["target"], "current")

    def test_editor_edit_makes_no_version(self):
        procedure = self._create_page(name="Procedure")
        law = self._create_page(name="Law")
        history = self.env["document.page.history"]
        domain = [("page_id", "=", procedure.id)]
        versions = history.search(domain)
        self.assertTrue(versions)
        self._as_user(self.editor, procedure).write({"related_page_ids": [(4, law.id)]})
        self.env.flush_all()
        self.assertEqual(history.search(domain), versions)

    def test_editor_edit_keeps_related_document_hidden_from_editor(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        guide = self._create_page(name="Guide")
        procedure.write({"related_page_ids": [(4, hidden_law.id)]})
        procedure_as_editor = self._as_user(self.editor, procedure)
        self.assertFalse(procedure_as_editor.related_page_ids)
        procedure_as_editor.write({"related_page_ids": [(6, 0, [guide.id])]})
        self.assertEqual(self._get_all_related_pages(procedure), guide | hidden_law)

    def test_editor_edit_keeps_hidden_related_document_read_before_by_superuser(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        guide = self._create_page(name="Guide")
        procedure.write({"related_page_ids": [(4, hidden_law.id)]})
        procedure_as_editor = self._as_user(self.editor, procedure)
        # another module reads the list as superuser in the same transaction
        self.assertEqual(procedure.sudo().related_page_ids, hidden_law)
        procedure_as_editor.write({"related_page_ids": [(6, 0, [guide.id])]})
        self.assertEqual(procedure_as_editor.related_page_ids, guide)
        self.assertEqual(self._get_all_related_pages(procedure), guide | hidden_law)

    def test_superuser_reads_hidden_related_document_after_editor_edit(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        guide = self._create_page(name="Guide")
        procedure.write({"related_page_ids": [(4, hidden_law.id)]})
        self._as_user(self.editor, procedure).write(
            {"related_page_ids": [(6, 0, [guide.id])]}
        )
        # another module reads the list as superuser in the same transaction
        self.assertEqual(procedure.sudo().related_page_ids, guide | hidden_law)

    def test_editor_edit_leaves_hidden_related_document_unreadable(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        guide = self._create_page(name="Guide")
        procedure.write({"related_page_ids": [(4, hidden_law.id)]})
        self._as_user(self.editor, procedure).write(
            {"related_page_ids": [(4, guide.id)]}
        )
        with self.assertRaises(AccessError):
            hidden_law.with_user(self.editor).mapped("name")

    def test_archived_related_document_is_not_listed(self):
        procedure = self._create_page(name="Procedure")
        law = self._create_page(name="Law")
        procedure.write({"related_page_ids": [(4, law.id)]})
        self._archive_page(law)
        self.assertFalse(self._as_user(self.editor, procedure).related_page_ids)

    def test_editor_edit_keeps_archived_related_document(self):
        procedure = self._create_page(name="Procedure")
        law = self._create_page(name="Law")
        guide = self._create_page(name="Guide")
        procedure.write({"related_page_ids": [(4, law.id)]})
        self._archive_page(law)
        self._as_user(self.editor, procedure).write(
            {"related_page_ids": [(6, 0, [guide.id])]}
        )
        law.action_unarchive()
        self.env.invalidate_all()
        self.assertEqual(procedure.related_page_ids, guide | law)

    def test_deleted_related_document_leaves_the_others(self):
        procedure = self._create_page(name="Procedure")
        law = self._create_page(name="Law")
        guide = self._create_page(name="Guide")
        procedure.write({"related_page_ids": [(6, 0, [law.id, guide.id])]})
        law.unlink()
        self.assertEqual(self._get_all_related_pages(procedure), guide)

    def test_copy_keeps_related_documents_the_copying_user_can_read(self):
        procedure = self._create_page(name="Procedure")
        law = self._create_page(name="Law")
        archived_law = self._create_page(name="Archived Law")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        procedure.write(
            {"related_page_ids": [(6, 0, (law | archived_law | hidden_law).ids)]}
        )
        self._archive_page(archived_law)
        procedure_copy = self._as_user(self.editor, procedure).copy()
        self.assertEqual(
            self._get_all_related_pages(procedure_copy), law | archived_law
        )

    def test_copy_leaves_out_hidden_related_document_read_before_by_superuser(self):
        procedure = self._create_page(name="Procedure")
        law = self._create_page(name="Law")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        procedure.write({"related_page_ids": [(6, 0, [law.id, hidden_law.id])]})
        procedure_as_editor = self._as_user(self.editor, procedure)
        # another module reads the list as superuser in the same transaction
        self.assertEqual(procedure.sudo().related_page_ids, law | hidden_law)
        procedure_copy = procedure_as_editor.copy()
        self.assertEqual(self._get_all_related_pages(procedure_copy), law)

    def test_copy_of_related_document_is_not_related(self):
        procedure = self._create_page(name="Procedure")
        law = self._create_page(name="Law")
        procedure.write({"related_page_ids": [(4, law.id)]})
        self._as_user(self.editor, law).copy()
        self.assertEqual(self._get_all_related_pages(procedure), law)

    def test_document_related_to_itself_raises(self):
        procedure = self._create_page(name="Procedure")
        with self.assertRaises(ValidationError) as ctx:
            self._as_user(self.editor, procedure).write(
                {"related_page_ids": [(4, procedure.id)]}
            )
        self.assertEqual(
            str(ctx.exception),
            "A document cannot be related to itself: Procedure",
        )

    def test_archived_document_related_to_itself_raises(self):
        law = self._create_page(name="Law")
        self._archive_page(law)
        with self.assertRaises(ValidationError) as ctx:
            self._as_user(self.editor, law).write({"related_page_ids": [(4, law.id)]})
        self.assertEqual(
            str(ctx.exception),
            "A document cannot be related to itself: Law",
        )

    def test_related_category_raises(self):
        procedure = self._create_page(name="Procedure")
        with self.assertRaises(ValidationError) as ctx:
            self._as_user(self.editor, procedure).write(
                {"related_page_ids": [(4, self.category.id)]}
            )
        self.assertEqual(
            str(ctx.exception),
            "Procedure cannot be related to a category. Remove the categories from "
            "its list first; some may be archived or hidden from you.",
        )

    def test_archived_category_related_raises(self):
        procedure = self._create_page(name="Procedure")
        self._archive_page(self.category)
        with self.assertRaises(ValidationError) as ctx:
            self._as_user(self.editor, procedure).write(
                {"related_page_ids": [(4, self.category.id)]}
            )
        self.assertEqual(
            str(ctx.exception),
            "Procedure cannot be related to a category. Remove the categories from "
            "its list first; some may be archived or hidden from you.",
        )

    def test_hidden_category_related_raises(self):
        procedure = self._create_page(name="Procedure")
        hidden_category = self.page_model.create(
            {
                "name": "Hidden Category",
                "type": "category",
                "company_id": self.other_company.id,
            }
        )
        # refused as any document the editor cannot read, not as a category
        with self.assertRaises(AccessError):
            self._as_user(self.editor, procedure).write(
                {"related_page_ids": [(4, hidden_category.id)]}
            )

    def test_hidden_document_related_raises(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        with self.assertRaises(AccessError):
            self._as_user(self.editor, procedure).write(
                {"related_page_ids": [(4, hidden_law.id)]}
            )

    def test_hidden_document_in_new_list_raises(self):
        procedure = self._create_page(name="Procedure")
        guide = self._create_page(name="Guide")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        with self.assertRaises(AccessError):
            self._as_user(self.editor, procedure).write(
                {"related_page_ids": [(6, 0, [guide.id, hidden_law.id])]}
            )

    def test_hidden_document_related_by_ids_raises(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        with self.assertRaises(AccessError):
            self._as_user(self.editor, procedure).write(
                {"related_page_ids": [hidden_law.id]}
            )

    def test_hidden_document_related_by_record_raises(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        # the record comes in the environment of the superuser
        with self.assertRaises(AccessError):
            self._as_user(self.editor, procedure).write(
                {"related_page_ids": hidden_law}
            )

    def test_hidden_document_related_by_ids_as_text_raises(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        # Odoo links ids written as text too: the database reads them as numbers
        with self.assertRaises(AccessError):
            self._as_user(self.editor, procedure).write(
                {"related_page_ids": [str(hidden_law.id)]}
            )

    def test_hidden_document_related_by_tuple_of_ids_as_text_raises(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        with self.assertRaises(AccessError):
            self._as_user(self.editor, procedure).write(
                {"related_page_ids": (str(hidden_law.id),)}
            )

    def test_hidden_category_related_by_id_as_text_raises(self):
        procedure = self._create_page(name="Procedure")
        hidden_category = self.page_model.create(
            {
                "name": "Hidden Category",
                "type": "category",
                "company_id": self.other_company.id,
            }
        )
        # refused as any document the editor cannot read, not as a category
        with self.assertRaises(AccessError):
            self._as_user(self.editor, procedure).write(
                {"related_page_ids": [str(hidden_category.id)]}
            )

    def test_hidden_related_document_named_again_raises(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        procedure.write({"related_page_ids": [(4, hidden_law.id)]})
        # refused as well: otherwise the editor would learn that it is in the list
        with self.assertRaises(AccessError):
            self._as_user(self.editor, procedure).write(
                {"related_page_ids": [(6, 0, [hidden_law.id])]}
            )

    def test_create_related_to_category_raises(self):
        with self.assertRaises(ValidationError) as ctx:
            self._as_user(self.editor, self.page_model).create(
                {
                    "name": "Procedure",
                    "type": "content",
                    "parent_id": self.category.id,
                    "content": "<p>Text</p>",
                    "draft_name": "1.0",
                    "draft_summary": "First version",
                    "related_page_ids": [(4, self.category.id)],
                }
            )
        self.assertEqual(
            str(ctx.exception),
            "Procedure cannot be related to a category. Remove the categories from "
            "its list first; some may be archived or hidden from you.",
        )

    def test_create_related_to_hidden_document_raises(self):
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        with self.assertRaises(AccessError):
            self._as_user(self.editor, self.page_model).create(
                {
                    "name": "Procedure",
                    "type": "content",
                    "parent_id": self.category.id,
                    "content": "<p>Text</p>",
                    "draft_name": "1.0",
                    "draft_summary": "First version",
                    "related_page_ids": [(4, hidden_law.id)],
                }
            )

    def test_create_related_to_hidden_document_by_ids_as_text_raises(self):
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        with self.assertRaises(AccessError):
            self._as_user(self.editor, self.page_model).create(
                {
                    "name": "Procedure",
                    "type": "content",
                    "parent_id": self.category.id,
                    "content": "<p>Text</p>",
                    "draft_name": "1.0",
                    "draft_summary": "First version",
                    "related_page_ids": [str(hidden_law.id)],
                }
            )

    def test_create_related_to_hidden_document_by_default_raises(self):
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        with self.assertRaises(AccessError):
            self._as_user(self.editor, self.page_model).with_context(
                default_related_page_ids=[hidden_law.id]
            ).create(
                {
                    "name": "Procedure",
                    "type": "content",
                    "parent_id": self.category.id,
                    "content": "<p>Text</p>",
                    "draft_name": "1.0",
                    "draft_summary": "First version",
                }
            )

    def test_import_related_to_category_is_refused(self):
        result = self._as_user(self.editor, self.page_model).load(
            ["name", "type", "parent_id/.id", "related_page_ids/.id"],
            [["Procedure", "content", str(self.category.id), str(self.category.id)]],
        )
        self.assertFalse(result["ids"])
        self.assertEqual(
            [message["message"] for message in result["messages"]],
            [
                "Procedure cannot be related to a category. Remove the categories "
                "from its list first; some may be archived or hidden from you."
            ],
        )

    def test_import_related_to_hidden_document_is_refused(self):
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        self.env["ir.model.data"].create(
            {
                "module": "__export__",
                "name": "hidden_law",
                "model": "document.page",
                "res_id": hidden_law.id,
            }
        )
        result = self._as_user(self.editor, self.page_model).load(
            ["name", "type", "parent_id/.id", "related_page_ids/id"],
            [["Procedure", "content", str(self.category.id), "__export__.hidden_law"]],
        )
        self.assertFalse(result["ids"])
        self.assertEqual(
            [message["message"] for message in result["messages"]],
            [
                "Uh-oh! Looks like you have stumbled upon some top-secret records."
                f"\n\nSorry, editor_test (id={self.editor.id}) doesn't have 'read' "
                "access to:\n- Document Page (document.page)\n\nIf you really, "
                "really need access, perhaps you can win over your friendly "
                "administrator with a batch of freshly baked cookies.\n\nThis seems "
                "to be a multi-company issue, but you do not have access to the "
                "proper company to access the record anyhow."
            ],
        )

    def test_document_without_links_turned_into_category(self):
        procedure = self._create_page(name="Procedure")
        law = self._create_page(name="Law")
        procedure.write({"related_page_ids": [(4, law.id)]})
        guide = self._create_page(name="Guide")
        self._as_user(self.editor, guide).write({"type": "category"})
        self.assertEqual(guide.type, "category")

    def test_category_with_related_document_raises(self):
        law = self._create_page(name="Law")
        with self.assertRaises(ValidationError) as ctx:
            self._as_user(self.editor, self.category).write(
                {"related_page_ids": [(4, law.id)]}
            )
        self.assertEqual(
            str(ctx.exception),
            "Test Category has related documents, so it cannot be a category. Remove "
            "them first; some may be archived or hidden from you.",
        )

    def test_related_document_turned_into_category_raises(self):
        procedure = self._create_page(name="Procedure")
        law = self._create_page(name="Law")
        procedure.write({"related_page_ids": [(4, law.id)]})
        with self.assertRaises(ValidationError) as ctx:
            self._as_user(self.editor, law).write({"type": "category"})
        self.assertEqual(
            str(ctx.exception),
            "Law is a related document of other documents, so it cannot be a "
            "category. Remove it from their lists first; some of those documents may "
            "be archived or hidden from you.",
        )

    def test_document_related_by_archived_document_turned_into_category_raises(self):
        procedure = self._create_page(name="Procedure")
        law = self._create_page(name="Law")
        procedure.write({"related_page_ids": [(4, law.id)]})
        self._archive_page(procedure)
        with self.assertRaises(ValidationError):
            self._as_user(self.editor, law).write({"type": "category"})

    def test_document_related_by_hidden_document_turned_into_category_raises(self):
        hidden_procedure = self._create_page(
            name="Hidden Procedure", company_id=self.other_company.id
        )
        law = self._create_page(name="Law")
        hidden_procedure.write({"related_page_ids": [(4, law.id)]})
        with self.assertRaises(ValidationError):
            self._as_user(self.editor, law).write({"type": "category"})

    def test_document_with_archived_related_document_turned_into_category_raises(self):
        procedure = self._create_page(name="Procedure")
        law = self._create_page(name="Law")
        procedure.write({"related_page_ids": [(4, law.id)]})
        self._archive_page(law)
        with self.assertRaises(ValidationError) as ctx:
            self._as_user(self.editor, procedure).write({"type": "category"})
        self.assertEqual(
            str(ctx.exception),
            "Procedure has related documents, so it cannot be a category. Remove "
            "them first; some may be archived or hidden from you.",
        )

    def test_document_with_hidden_related_document_turned_into_category_raises(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        procedure.write({"related_page_ids": [(4, hidden_law.id)]})
        with self.assertRaises(ValidationError):
            self._as_user(self.editor, procedure).write({"type": "category"})

    def test_document_with_hidden_related_emptied_and_turned_into_category_raises(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        procedure.write({"related_page_ids": [(4, hidden_law.id)]})
        # emptying the list keeps the link the editor cannot see
        with self.assertRaises(ValidationError):
            self._as_user(self.editor, procedure).write(
                {"type": "category", "related_page_ids": [(6, 0, [])]}
            )

    def test_editor_search_related_set_ignores_hidden_related_document(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        guide = self._create_page(name="Guide")
        law = self._create_page(name="Law")
        procedure.write({"related_page_ids": [(4, hidden_law.id)]})
        guide.write({"related_page_ids": [(4, law.id)]})
        pages = self._as_user(self.editor, self.page_model).search(
            [("id", "in", (procedure | guide).ids), ("related_page_ids", "!=", False)]
        )
        self.assertEqual(pages, guide)

    def test_editor_search_related_not_set_ignores_hidden_related_document(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        guide = self._create_page(name="Guide")
        law = self._create_page(name="Law")
        procedure.write({"related_page_ids": [(4, hidden_law.id)]})
        guide.write({"related_page_ids": [(4, law.id)]})
        pages = self._as_user(self.editor, self.page_model).search(
            [("id", "in", (procedure | guide).ids), ("related_page_ids", "=", False)]
        )
        self.assertEqual(pages, procedure)

    def test_editor_search_related_old_operator_ignores_hidden_related_document(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        guide = self._create_page(name="Guide")
        law = self._create_page(name="Law")
        procedure.write({"related_page_ids": [(4, hidden_law.id)]})
        guide.write({"related_page_ids": [(4, law.id)]})
        pages = self._as_user(self.editor, self.page_model).search(
            [("id", "in", (procedure | guide).ids), ("related_page_ids", "<>", False)]
        )
        self.assertEqual(pages, guide)

    def test_editor_search_related_by_name_ignores_hidden_related_document(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        guide = self._create_page(name="Guide")
        law = self._create_page(name="Law")
        procedure.write({"related_page_ids": [(4, hidden_law.id)]})
        guide.write({"related_page_ids": [(4, law.id)]})
        pages = self._as_user(self.editor, self.page_model).search(
            [
                ("id", "in", (procedure | guide).ids),
                ("related_page_ids", "ilike", "Law"),
            ]
        )
        self.assertEqual(pages, guide)

    def test_editor_search_related_in_ids_ignores_hidden_related_document(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        guide = self._create_page(name="Guide")
        law = self._create_page(name="Law")
        procedure.write({"related_page_ids": [(4, hidden_law.id)]})
        guide.write({"related_page_ids": [(4, law.id)]})
        pages = self._as_user(self.editor, self.page_model).search(
            [("related_page_ids", "in", (hidden_law | law).ids)]
        )
        self.assertEqual(pages, guide)

    def test_editor_search_related_equal_id_ignores_hidden_related_document(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        procedure.write({"related_page_ids": [(4, hidden_law.id)]})
        pages = self._as_user(self.editor, self.page_model).search(
            [("related_page_ids", "=", hidden_law.id)]
        )
        self.assertFalse(pages)

    def test_editor_search_related_not_in_ids_ignores_hidden_related_document(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        guide = self._create_page(name="Guide")
        law = self._create_page(name="Law")
        procedure.write({"related_page_ids": [(4, hidden_law.id)]})
        guide.write({"related_page_ids": [(4, law.id)]})
        pages = self._as_user(self.editor, self.page_model).search(
            [
                ("id", "in", (procedure | guide).ids),
                ("related_page_ids", "not in", (hidden_law | law).ids),
            ]
        )
        self.assertEqual(pages, procedure)

    def test_editor_search_related_not_equal_id_ignores_hidden_related_document(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        procedure.write({"related_page_ids": [(4, hidden_law.id)]})
        pages = self._as_user(self.editor, self.page_model).search(
            [("id", "=", procedure.id), ("related_page_ids", "!=", hidden_law.id)]
        )
        self.assertEqual(pages, procedure)

    def test_editor_search_related_child_of_ignores_hidden_related_document(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        guide = self._create_page(name="Guide")
        law = self._create_page(name="Law")
        procedure.write({"related_page_ids": [(4, hidden_law.id)]})
        guide.write({"related_page_ids": [(4, law.id)]})
        pages = self._as_user(self.editor, self.page_model).search(
            [("related_page_ids", "child_of", self.category.id)]
        )
        self.assertEqual(pages, guide)

    def test_editor_search_related_parent_of_ignores_hidden_related_document(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        guide = self._create_page(name="Guide")
        law = self._create_page(name="Law", parent_id=hidden_law.id)
        procedure.write({"related_page_ids": [(4, hidden_law.id)]})
        guide.write({"related_page_ids": [(4, law.id)]})
        pages = self._as_user(self.editor, self.page_model).search(
            [("related_page_ids", "parent_of", law.id)]
        )
        self.assertEqual(pages, guide)

    def test_editor_search_related_any_ignores_hidden_related_document(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        guide = self._create_page(name="Guide")
        law = self._create_page(name="Law")
        procedure.write({"related_page_ids": [(4, hidden_law.id)]})
        guide.write({"related_page_ids": [(4, law.id)]})
        pages = self._as_user(self.editor, self.page_model).search(
            [("related_page_ids", "any", [("id", "in", (hidden_law | law).ids)])]
        )
        self.assertEqual(pages, guide)

    def test_editor_search_related_not_any_ignores_hidden_related_document(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        guide = self._create_page(name="Guide")
        law = self._create_page(name="Law")
        procedure.write({"related_page_ids": [(4, hidden_law.id)]})
        guide.write({"related_page_ids": [(4, law.id)]})
        pages = self._as_user(self.editor, self.page_model).search(
            [
                ("id", "in", (procedure | guide).ids),
                ("related_page_ids", "not any", [("id", "in", (hidden_law | law).ids)]),
            ]
        )
        self.assertEqual(pages, procedure)

    def test_editor_count_related_set_ignores_hidden_related_document(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        guide = self._create_page(name="Guide")
        law = self._create_page(name="Law")
        procedure.write({"related_page_ids": [(4, hidden_law.id)]})
        guide.write({"related_page_ids": [(4, law.id)]})
        count = self._as_user(self.editor, self.page_model).search_count(
            [("id", "in", (procedure | guide).ids), ("related_page_ids", "!=", False)]
        )
        self.assertEqual(count, 1)

    def test_editor_group_related_set_ignores_hidden_related_document(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        guide = self._create_page(name="Guide")
        law = self._create_page(name="Law")
        procedure.write({"related_page_ids": [(4, hidden_law.id)]})
        guide.write({"related_page_ids": [(4, law.id)]})
        groups = self._as_user(self.editor, self.page_model).read_group(
            [("id", "in", (procedure | guide).ids), ("related_page_ids", "!=", False)],
            ["type"],
            ["type"],
        )
        self.assertEqual([group["type_count"] for group in groups], [1])
        # opening the group in the list searches the domain as it was given
        self.assertEqual(
            groups[0]["__domain"],
            [
                "&",
                "&",
                ("id", "in", (procedure | guide).ids),
                ("related_page_ids", "!=", False),
                ("type", "=", "content"),
            ],
        )

    def test_editor_search_related_set_finds_archived_related_document(self):
        procedure = self._create_page(name="Procedure")
        law = self._create_page(name="Law")
        procedure.write({"related_page_ids": [(4, law.id)]})
        self._archive_page(law)
        pages = self._as_user(self.editor, self.page_model).search(
            [("id", "=", procedure.id), ("related_page_ids", "!=", False)]
        )
        self.assertEqual(pages, procedure)

    def test_superuser_search_related_set_finds_hidden_related_document(self):
        procedure = self._create_page(name="Procedure")
        hidden_law = self._create_page(
            name="Hidden Law", company_id=self.other_company.id
        )
        procedure.write({"related_page_ids": [(4, hidden_law.id)]})
        pages = self.page_model.search(
            [("id", "=", procedure.id), ("related_page_ids", "!=", False)]
        )
        self.assertEqual(pages, procedure)
