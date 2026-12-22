# Copyright NuoBiT - Frank Cespedes <fcespedes@nuobit.com>
# Copyright 2025 NuoBiT - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl)

{
    "name": "Base User Update Partner",
    "summary": "This module allows modifying the contact related to Users. To do so, "
    "you must belong to the 'Change user related partner' group, listed under 'Extra "
    "Rights' on the user form in developer mode",
    "version": "19.0.1.0.0",
    "category": "Hidden",
    "author": "NuoBiT Solutions SL",
    "website": "https://github.com/nuobit/odoo-addons",
    "license": "AGPL-3",
    "depends": [
        "base",
        "web",
    ],
    "data": [
        "security/res_groups_security.xml",
        "views/res_users_views.xml",
    ],
}
