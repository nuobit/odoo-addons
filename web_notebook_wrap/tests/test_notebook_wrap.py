# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from lxml import etree

from odoo.tests import TransactionCase


class TestNotebookWrap(TransactionCase):
    def test_copied_notebook_wraps(self):
        # As account does for invoices, copy the notebook before the end of the bundle
        self.env["ir.asset"].create(
            {
                "name": "Notebook copy",
                "bundle": "web.assets_backend",
                "directive": "after",
                "target": "web/static/src/views/form/form_controller.xml",
                "path": "web_notebook_wrap/static/tests/notebook_copy.xml",
            }
        )
        qweb = self.env["ir.qweb"]
        files, _remains = qweb._get_asset_content("web.assets_backend")
        bundle = qweb._get_asset_bundle("web.assets_backend", files, env=self.env)
        templates = etree.fromstring("<templates>%s</templates>" % bundle.xml())
        tabs = templates.find("t[@t-name='web_notebook_wrap.NotebookCopy']//ul")
        self.assertNotIn("flex-nowrap", tabs.get("t-attf-class"))
