# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from lxml import etree

from odoo.tests.common import TransactionCase, tagged
from odoo.tools.safe_eval import safe_eval


# Once every module is installed: one that loads later could still change the form
@tagged("post_install", "-at_install")
class TestMgmtsystemNonconformityAnyDocument(TransactionCase):
    def setUp(self):
        super().setUp()
        self.page_model = self.env["document.page"]

    def _procedures_domain(self):
        # The domain the procedures picker of the nonconformity form carries
        view = self.env["mgmtsystem.nonconformity"].fields_view_get(
            view_id=self.env.ref(
                "mgmtsystem_nonconformity.view_mgmtsystem_nonconformity_form"
            ).id,
            view_type="form",
        )
        [node] = etree.fromstring(view["arch"]).xpath("//field[@name='procedure_ids']")
        return safe_eval(node.get("domain"))

    def test_document_without_category_offered(self):
        """A document that no category holds is offered."""
        document = self.page_model.create(
            {"name": "Visitor guide", "type": "content", "content": "Test"}
        )
        self.assertIn(document, self.page_model.search(self._procedures_domain()))

    def test_documents_of_unclassified_category_offered(self):
        """The documents under a category with no type are offered, at any
        depth."""
        category = self.page_model.create({"name": "Records", "type": "category"})
        document = self.page_model.create(
            {
                "name": "Cleaning record",
                "type": "content",
                "parent_id": category.id,
                "content": "Test",
            }
        )
        subcategory = self.page_model.create(
            {"name": "Laboratory", "type": "category", "parent_id": category.id}
        )
        nested_document = self.page_model.create(
            {
                "name": "Spill record",
                "type": "content",
                "parent_id": subcategory.id,
                "content": "Test",
            }
        )
        offered = self.page_model.search(self._procedures_domain())
        self.assertIn(document, offered)
        self.assertIn(nested_document, offered)

    def test_document_of_classified_category_offered(self):
        """The documents under a category with a type are still offered."""
        category = self.page_model.create(
            {
                "name": "Operations",
                "type": "category",
                "mgmtsystem_category_type": "procedure",
            }
        )
        document = self.page_model.create(
            {
                "name": "Waste handling",
                "type": "content",
                "parent_id": category.id,
                "content": "Test",
            }
        )
        self.assertIn(document, self.page_model.search(self._procedures_domain()))

    def test_categories_not_offered(self):
        """A category is never offered, with a type or without one."""
        category = self.page_model.create({"name": "Records", "type": "category"})
        classified_category = self.page_model.create(
            {
                "name": "Operations",
                "type": "category",
                "mgmtsystem_category_type": "procedure",
            }
        )
        offered = self.page_model.search(self._procedures_domain())
        self.assertNotIn(category, offered)
        self.assertNotIn(classified_category, offered)
