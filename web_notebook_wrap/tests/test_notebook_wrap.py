# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.tests import HttpCase, tagged

# These tests run on a real form, not on Odoo 16's QUnit page: filtered to one
# module, that page's suite can end before the bus's test helper gets its
# answer, and the request the page then cuts is logged as an ERROR.

FORM_READY = (
    "document.querySelectorAll('.o_form_view .o_notebook_headers .nav-item')"
    ".length >= 2"
)

# Puts the markup in a box 300 px wide, right after the form's own notebook,
# and passes when the box's second tab is on a lower line than its first.
SECOND_TAB_ON_A_LOWER_LINE = """
const box = document.createElement("div");
box.style.width = "300px";
box.innerHTML = `%s`;
document.querySelector(".o_form_view .o_notebook").after(box);
const [first, second] = box.querySelectorAll(".nav-item");
if (second.offsetTop > first.offsetTop) {
    console.log("test successful");
} else {
    console.error("the second tab is on the same line as the first");
}
"""


@tagged("post_install", "-at_install")
class TestNotebookWrap(HttpCase):
    def _run_on_admin_user_form(self, code):
        # The Users menu's action: without it, the record opens in the simple
        # user form, which has no notebook.
        action = self.env.ref("base.action_res_users")
        admin = self.env.ref("base.user_admin")
        self.browser_js(
            f"/web#id={admin.id}&action={action.id}&model=res.users&view_type=form",
            code,
            FORM_READY,
            login="admin",
        )

    def test_odoo_notebook_keeps_its_classes_and_wraps(self):
        # The user form's notebook is Odoo's own. At 150 px wide, its first two
        # tabs, «Access Rights» and «Preferences», no longer fit side by side.
        self._run_on_admin_user_form(
            """
            const notebook = document.querySelector(".o_form_view .o_notebook");
            notebook.style.setProperty("width", "150px", "important");
            const tabList = notebook.querySelector(".o_notebook_headers .nav");
            const [first, second] = tabList.querySelectorAll(".nav-item");
            if (!tabList.classList.contains("flex-nowrap")) {
                console.error("the tab list has lost Odoo's flex-nowrap class");
            } else if (second.offsetTop <= first.offsetTop) {
                console.error("the second tab is on the same line as the first");
            } else {
                console.log("test successful");
            }
            """
        )

    def test_copied_template_wraps(self):
        # A copy of Odoo's template, such as the invoice form's, keeps the
        # classes Odoo writes on the tab list.
        self._run_on_admin_user_form(
            SECOND_TAB_ON_A_LOWER_LINE
            % """
            <div class="o_notebook d-flex w-100 horizontal flex-column">
              <div class="o_notebook_headers">
                <ul class="nav nav-tabs flex-row flex-nowrap">
                  <li class="nav-item flex-nowrap cursor-pointer">
                    <a class="nav-link active" href="#">The first tab, quite long</a>
                  </li>
                  <li class="nav-item flex-nowrap cursor-pointer">
                    <a class="nav-link" href="#">The second tab, also long</a>
                  </li>
                </ul>
              </div>
            </div>
            """
        )

    def test_restyled_tab_list_wraps(self):
        # Another module's template draws the tabs as pills, and keeps the rest
        # of Odoo's classes.
        self._run_on_admin_user_form(
            SECOND_TAB_ON_A_LOWER_LINE
            % """
            <div class="o_notebook d-flex w-100 horizontal flex-column">
              <div class="o_notebook_headers">
                <ul class="nav nav-pills flex-row flex-nowrap">
                  <li class="nav-item flex-nowrap cursor-pointer">
                    <a class="nav-link active" href="#">The first tab, quite long</a>
                  </li>
                  <li class="nav-item flex-nowrap cursor-pointer">
                    <a class="nav-link" href="#">The second tab, also long</a>
                  </li>
                </ul>
              </div>
            </div>
            """
        )

    def test_tab_list_inside_another_element_wraps(self):
        # Another module's template puts the tab list inside an element of its
        # own, within the headers.
        self._run_on_admin_user_form(
            SECOND_TAB_ON_A_LOWER_LINE
            % """
            <div class="o_notebook d-flex w-100 horizontal flex-column">
              <div class="o_notebook_headers">
                <div class="o_tab_list_holder">
                  <ul class="nav nav-tabs flex-row flex-nowrap">
                    <li class="nav-item flex-nowrap cursor-pointer">
                      <a class="nav-link active" href="#">The first tab, quite long</a>
                    </li>
                    <li class="nav-item flex-nowrap cursor-pointer">
                      <a class="nav-link" href="#">The second tab, also long</a>
                    </li>
                  </ul>
                </div>
              </div>
            </div>
            """
        )
