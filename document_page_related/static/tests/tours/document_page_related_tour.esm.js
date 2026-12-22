/* Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
   License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl). */

import {registry} from "@web/core/registry";

const list = '.o_field_widget[name="related_page_ids"]';

registry.category("web_tour.tours").add("document_page_related_tour", {
    steps: () => [
        {
            content: "open the tab of the related documents",
            trigger: '.nav-link:contains("Related Documents")',
            run: "click",
        },
        {
            content: "add related documents",
            trigger: list + " .o_field_x2many_list_row_add a",
            run: "click",
        },
        {
            content: "the dialog shows the columns of the documents menu",
            trigger: '.modal th[data-name="content_date"]',
        },
        {
            content: "the dialog lists the documents",
            trigger: '.modal .o_data_row:contains("Law")',
        },
        {
            content: "the dialog does not offer to create a document",
            trigger: ".modal-footer:has(.o_select_button):not(:has(.o_create_button))",
        },
        {
            content: "select the law",
            trigger: '.modal .o_data_row:contains("Law") .o_list_record_selector input',
            run: "click",
        },
        {
            content: "select the guide",
            trigger:
                '.modal .o_data_row:contains("Guide") .o_list_record_selector input',
            run: "click",
        },
        {
            content: "add the selected documents",
            trigger: ".modal-footer .o_select_button",
            run: "click",
        },
        {
            content: "the guide is in the list",
            trigger: list + ' .o_data_row:contains("Guide")',
        },
        {
            content: "the law is in the list, with its category",
            trigger: list + ' .o_data_row:contains("Law"):contains("Quality")',
        },
        {
            content: "save the document",
            trigger: ".o_form_button_save",
            run: "click",
        },
        {
            content: "the document is saved",
            trigger: ".o_form_saved",
        },
        {
            content: "open the tab again",
            trigger: '.nav-link:contains("Related Documents")',
            run: "click",
        },
        {
            content: "remove the guide",
            trigger: list + ' .o_data_row:contains("Guide") .o_list_record_remove',
            run: "click",
        },
        {
            content: "the guide is no longer in the list",
            trigger: list + ':not(:has(.o_data_row:contains("Guide")))',
        },
        {
            content: "save the document without the guide",
            trigger: ".o_form_button_save",
            run: "click",
        },
        {
            content: "the document is saved again",
            trigger: ".o_form_saved",
        },
        {
            content: "the law's arrow shows only its icon, its title as tooltip",
            trigger:
                list +
                ' .o_data_row:contains("Law") button[name="action_open_page"][data-tooltip="Open"]:has(i.fa-arrow-right):not(:has(span))',
            run: "click",
        },
        {
            content: "the breadcrumbs lead back to the document",
            trigger: '.breadcrumb-item:contains("Procedure")',
        },
        {
            content: "the law opens in the same tab",
            trigger: '.o_last_breadcrumb_item.active:contains("Law")',
        },
    ],
});
