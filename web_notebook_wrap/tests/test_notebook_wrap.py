# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests import HttpCase, tagged

from odoo.addons.web.tests.test_js import unit_test_error_checker


@tagged("post_install", "-at_install")
class TestNotebookWrap(HttpCase):
    def test_notebook_wrap(self):
        # The tests are in static/tests/notebook_wrap.test.js. They run on
        # Odoo's unit test page, not on a form of the web client: in a test
        # run, Odoo 19's web client also loads Odoo's own tours, which need
        # web_tour and bus, two modules this one does not depend on.
        unit_tests = self.env["ir.asset"]._get_asset_paths("web.assets_unit_tests", {})
        # Hoot counts a run without tests as passed: the file has to be there.
        self.assertIn(
            "/web_notebook_wrap/static/tests/notebook_wrap.test.js",
            [path for path, *_ in unit_tests],
        )
        self.browser_js(
            "/web/tests?headless&loglevel=2&preset=desktop&timeout=15000"
            "&filter=%22@web_notebook_wrap/%22",
            "",
            "",
            login="admin",
            timeout=300,
            success_signal="[HOOT] Test suite succeeded",
            error_checker=unit_test_error_checker,
        )
