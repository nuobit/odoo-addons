/* Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
   License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl). */

import {Component, xml} from "@odoo/owl";
import {expect, test} from "@odoo/hoot";
import {Notebook} from "@web/core/notebook/notebook";
import {mountWithCleanup} from "@web/../tests/web_test_helpers";
import {queryAll} from "@odoo/hoot-dom";

// Each test draws two tabs in a box too narrow for both, and the second one has
// to fall to a lower line than the first.

test("the tabs of Odoo's notebook wrap, and its list keeps flex-nowrap", async () => {
    class Parent extends Component {
        static components = {Notebook};
        static props = ["*"];
        static template = xml`
            <div style="width: 150px">
                <Notebook>
                    <t t-set-slot="access_rights" title="'Access Rights'" isVisible="true"/>
                    <t t-set-slot="preferences" title="'Preferences'" isVisible="true"/>
                </Notebook>
            </div>`;
    }
    await mountWithCleanup(Parent);

    // The style rule finds the list by this class.
    expect(".o_notebook_headers .nav").toHaveClass("flex-nowrap");
    const [first, second] = queryAll(".o_notebook_headers .nav-item");
    expect(second.offsetTop).toBeGreaterThan(first.offsetTop);
});

test("the tabs of a copy of Odoo's template wrap", async () => {
    // As the invoice form's notebook, whose template is a copy of Odoo's.
    class CopiedNotebook extends Component {
        static props = ["*"];
        static template = xml`
            <div style="width: 300px">
                <div class="o_notebook d-flex w-100 horizontal flex-column">
                    <div class="o_notebook_headers">
                        <ul class="nav nav-tabs flex-row flex-nowrap">
                            <li class="nav-item flex-nowrap">
                                <a class="nav-link active" href="#">The first tab, quite long</a>
                            </li>
                            <li class="nav-item flex-nowrap">
                                <a class="nav-link" href="#">The second tab, also long</a>
                            </li>
                        </ul>
                    </div>
                </div>
            </div>`;
    }
    await mountWithCleanup(CopiedNotebook);

    const [first, second] = queryAll(".nav-item");
    expect(second.offsetTop).toBeGreaterThan(first.offsetTop);
});

test("the tabs that another module draws as pills wrap", async () => {
    class PillsNotebook extends Component {
        static props = ["*"];
        static template = xml`
            <div style="width: 300px">
                <div class="o_notebook d-flex w-100 horizontal flex-column">
                    <div class="o_notebook_headers">
                        <ul class="nav nav-pills flex-row flex-nowrap">
                            <li class="nav-item flex-nowrap">
                                <a class="nav-link active" href="#">The first tab, quite long</a>
                            </li>
                            <li class="nav-item flex-nowrap">
                                <a class="nav-link" href="#">The second tab, also long</a>
                            </li>
                        </ul>
                    </div>
                </div>
            </div>`;
    }
    await mountWithCleanup(PillsNotebook);

    const [first, second] = queryAll(".nav-item");
    expect(second.offsetTop).toBeGreaterThan(first.offsetTop);
});

test("the tabs of a list inside another element of the headers wrap", async () => {
    class HeldListNotebook extends Component {
        static props = ["*"];
        static template = xml`
            <div style="width: 300px">
                <div class="o_notebook d-flex w-100 horizontal flex-column">
                    <div class="o_notebook_headers">
                        <div class="o_tab_list_holder">
                            <ul class="nav nav-tabs flex-row flex-nowrap">
                                <li class="nav-item flex-nowrap">
                                    <a class="nav-link active" href="#">The first tab, quite long</a>
                                </li>
                                <li class="nav-item flex-nowrap">
                                    <a class="nav-link" href="#">The second tab, also long</a>
                                </li>
                            </ul>
                        </div>
                    </div>
                </div>
            </div>`;
    }
    await mountWithCleanup(HeldListNotebook);

    const [first, second] = queryAll(".nav-item");
    expect(second.offsetTop).toBeGreaterThan(first.offsetTop);
});
