# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

{
    "name": "Product Expiry Removal Required Generic Lot",
    "summary": "Keep the generic lots without dates and do not ask for them",
    "version": "14.0.1.0.0",
    "category": "Inventory/Inventory",
    "author": "NuoBiT Solutions, S.L.",
    "website": "https://github.com/nuobit/odoo-addons",
    "license": "AGPL-3",
    "depends": [
        "product_expiry_removal_required",
        "stock_lot_generic",
    ],
    "data": [
        "views/stock_production_lot_views.xml",
    ],
    "auto_install": True,
    "post_init_hook": "post_init_hook",
}
