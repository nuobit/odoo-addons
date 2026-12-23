# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

{
    "name": "Management System Audit External Auditor",
    "summary": "Pick contacts that are not Odoo users as auditors of an audit",
    "version": "14.0.1.0.0",
    "category": "Management System",
    "author": "NuoBiT Solutions, S.L.",
    "website": "https://github.com/nuobit/odoo-addons",
    "license": "AGPL-3",
    "depends": [
        "mgmtsystem_audit",
    ],
    "data": [
        "views/assets.xml",
        "views/mgmtsystem_audit_views.xml",
        "report/audit.xml",
        "report/verification.xml",
    ],
}
