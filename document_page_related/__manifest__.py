# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

{
    "name": "Document Page Related Documents",
    "summary": "Relate a document page to other document pages "
    "and open them from its form.",
    "version": "19.0.1.0.0",
    "license": "AGPL-3",
    "author": "NuoBiT Solutions SL",
    "website": "https://github.com/nuobit/odoo-addons",
    "category": "Knowledge Management",
    "depends": [
        "document_page",
    ],
    "data": [
        "views/document_page_views.xml",
    ],
    "assets": {
        "web.assets_tests": [
            "document_page_related/static/tests/tours/document_page_related_tour.esm.js",
        ],
    },
}
