# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from psycopg2 import OperationalError, errorcodes

from odoo import SUPERUSER_ID, api
from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase, tagged
from odoo.tools import mute_logger


# Two requests at the same time, each on a cursor of its own: the first commits, as
# a request does at its end, and the second sends what it would commit without
# committing it, so that a failed test leaves nothing behind. The two documents are
# committed too, and deleted at the end. A serialization failure is told by the code
# of its OperationalError, as the server does before running the request again:
# psycopg2 2.7, which Odoo 14 supports, has no class of its own for it
@tagged("post_install", "-at_install")
class TestDocumentPageRelatedConcurrency(TransactionCase):
    def setUp(self):
        super().setUp()
        with self.registry.cursor() as cr:
            pages = api.Environment(cr, SUPERUSER_ID, {})["document.page"].create(
                [self._page_vals(name="Procedure"), self._page_vals(name="Law")]
            )
        self.addCleanup(self._delete_pages, pages.ids)
        self.procedure_id, self.law_id = pages.ids

    def _page_vals(self, **vals):
        defaults = {
            "name": "Test Page",
            "type": "content",
            "content": "<p>Text</p>",
            "draft_name": "1.0",
            "draft_summary": "First version",
        }
        defaults.update(vals)
        return defaults

    def _delete_pages(self, page_ids):
        with self.registry.cursor() as cr:
            api.Environment(cr, SUPERUSER_ID, {})["document.page"].browse(
                page_ids
            ).unlink()

    def _start_request(self):
        # the request sees the database as it is at its first query; the tests check
        # English messages
        cr = self.registry.cursor()
        self.addCleanup(cr.close)
        cr.execute("SELECT 1")
        return api.Environment(cr, SUPERUSER_ID, {"lang": "en_US"})

    def test_category_change_after_concurrent_link_raises(self):
        first = self._start_request()
        second = self._start_request()
        first["document.page"].browse(self.procedure_id).write(
            {"related_page_ids": [(6, 0, [self.law_id])]}
        )
        first.cr.commit()
        with mute_logger("odoo.sql_db"), self.assertRaises(OperationalError) as ctx:
            second["document.page"].browse(self.law_id).write({"type": "category"})
            second["document.page"].flush()
        self.assertEqual(ctx.exception.pgcode, errorcodes.SERIALIZATION_FAILURE)
        # the server rolls the refused request back and runs it again: the check
        # then sees the link
        second.cr.rollback()
        with self.assertRaises(ValidationError) as ctx:
            second["document.page"].browse(self.law_id).write({"type": "category"})
        self.assertEqual(
            str(ctx.exception),
            "Law is a related document of other documents, so it cannot be a "
            "category. Remove it from their lists first; some of those documents may "
            "be archived or hidden from you.",
        )

    def test_link_after_concurrent_category_change_raises(self):
        first = self._start_request()
        second = self._start_request()
        first["document.page"].browse(self.law_id).write({"type": "category"})
        first.cr.commit()
        with mute_logger("odoo.sql_db"), self.assertRaises(OperationalError) as ctx:
            second["document.page"].browse(self.procedure_id).write(
                {"related_page_ids": [(6, 0, [self.law_id])]}
            )
            second["document.page"].flush()
        self.assertEqual(ctx.exception.pgcode, errorcodes.SERIALIZATION_FAILURE)
        # the server rolls the refused request back and runs it again: the check
        # then sees the category
        second.cr.rollback()
        with self.assertRaises(ValidationError) as ctx:
            second["document.page"].browse(self.procedure_id).write(
                {"related_page_ids": [(6, 0, [self.law_id])]}
            )
        self.assertEqual(
            str(ctx.exception),
            "Procedure cannot be related to a category. Remove the categories from "
            "its list first; some may be archived or hidden from you.",
        )

    def test_add_after_concurrent_category_change_raises(self):
        first = self._start_request()
        second = self._start_request()
        first["document.page"].browse(self.law_id).write({"type": "category"})
        first.cr.commit()
        with mute_logger("odoo.sql_db"), self.assertRaises(OperationalError) as ctx:
            second["document.page"].browse(self.procedure_id).write(
                {"related_page_ids": [(4, self.law_id)]}
            )
            second["document.page"].flush()
        self.assertEqual(ctx.exception.pgcode, errorcodes.SERIALIZATION_FAILURE)

    def test_link_by_ids_after_concurrent_category_change_raises(self):
        first = self._start_request()
        second = self._start_request()
        first["document.page"].browse(self.law_id).write({"type": "category"})
        first.cr.commit()
        with mute_logger("odoo.sql_db"), self.assertRaises(OperationalError) as ctx:
            second["document.page"].browse(self.procedure_id).write(
                {"related_page_ids": [self.law_id]}
            )
            second["document.page"].flush()
        self.assertEqual(ctx.exception.pgcode, errorcodes.SERIALIZATION_FAILURE)

    def test_link_by_ids_as_text_after_concurrent_category_change_raises(self):
        first = self._start_request()
        second = self._start_request()
        first["document.page"].browse(self.law_id).write({"type": "category"})
        first.cr.commit()
        with mute_logger("odoo.sql_db"), self.assertRaises(OperationalError) as ctx:
            second["document.page"].browse(self.procedure_id).write(
                {"related_page_ids": [str(self.law_id)]}
            )
            second["document.page"].flush()
        self.assertEqual(ctx.exception.pgcode, errorcodes.SERIALIZATION_FAILURE)

    def test_link_by_record_after_concurrent_category_change_raises(self):
        first = self._start_request()
        second = self._start_request()
        first["document.page"].browse(self.law_id).write({"type": "category"})
        first.cr.commit()
        law = second["document.page"].browse(self.law_id)
        with mute_logger("odoo.sql_db"), self.assertRaises(OperationalError) as ctx:
            second["document.page"].browse(self.procedure_id).write(
                {"related_page_ids": law}
            )
            second["document.page"].flush()
        self.assertEqual(ctx.exception.pgcode, errorcodes.SERIALIZATION_FAILURE)

    def test_create_after_concurrent_category_change_raises(self):
        first = self._start_request()
        second = self._start_request()
        first["document.page"].browse(self.law_id).write({"type": "category"})
        first.cr.commit()
        with mute_logger("odoo.sql_db"), self.assertRaises(OperationalError) as ctx:
            second["document.page"].create(
                self._page_vals(name="Guide", related_page_ids=[(6, 0, [self.law_id])])
            )
            second["document.page"].flush()
        self.assertEqual(ctx.exception.pgcode, errorcodes.SERIALIZATION_FAILURE)

    def test_create_by_default_after_concurrent_category_change_raises(self):
        first = self._start_request()
        second = self._start_request()
        first["document.page"].browse(self.law_id).write({"type": "category"})
        first.cr.commit()
        page_model = second["document.page"].with_context(
            default_related_page_ids=[(6, 0, [self.law_id])]
        )
        with mute_logger("odoo.sql_db"), self.assertRaises(OperationalError) as ctx:
            page_model.create(self._page_vals(name="Guide"))
            page_model.flush()
        self.assertEqual(ctx.exception.pgcode, errorcodes.SERIALIZATION_FAILURE)
