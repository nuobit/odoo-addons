/* Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
   License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl). */

odoo.define("mgmtsystem_audit_external_auditor.tour", function (require) {
    "use strict";

    var tour = require("web_tour.tour");
    var list = '.o_field_widget[name="auditor_partner_ids"]';

    tour.register(
        "mgmtsystem_audit_external_auditor_tour",
        {
            test: true,
        },
        [
            {
                content: "edit the audit",
                trigger: ".o_form_button_edit",
            },
            {
                content: "add an external auditor, under the list of users",
                trigger:
                    '.o_field_widget[name="auditor_user_ids"] ~ ' +
                    list +
                    " .o_field_x2many_list_row_add a",
                extra_trigger: ".o_form_editable",
            },
            {
                content: "the dialog lists the contact, but not the one of a user",
                trigger:
                    '.modal-body:has(.o_data_row:contains("Jane Doe")):not(:has(.o_data_row:contains("Audit Manager")))',
                run: function () {
                    // Only wait for it
                },
            },
            {
                content: "the dialog does not offer to create a contact",
                trigger:
                    '.modal-footer:has(.o_select_button):not(:has(button:contains("Create")))',
                run: function () {
                    // Only wait for it
                },
            },
            {
                content: "select the contact",
                trigger:
                    '.o_data_row:contains("Jane Doe") .o_list_record_selector input',
            },
            {
                content: "add the selected contact",
                trigger: ".modal-footer .o_select_button",
            },
            {
                content: "save the audit, with the contact in the list",
                trigger: ".o_form_button_save",
                extra_trigger:
                    list + ' .o_data_row:contains("Certification Body, Jane Doe")',
            },
            {
                content: "go back to the audits",
                trigger: '.breadcrumb-item a:contains("Audits")',
                extra_trigger: ".o_form_button_edit",
            },
            {
                content: "open the calendar",
                trigger: ".o_switch_view.o_calendar",
            },
            {
                content: "open the audit in the calendar",
                trigger: '.fc-event:contains("Annual Audit")',
            },
            {
                content: "the calendar shows the external auditor",
                trigger: '.o_cw_popover:contains("Certification Body, Jane Doe")',
                run: function () {
                    // Only wait for it
                },
            },
        ]
    );
});
