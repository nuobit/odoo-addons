# Copyright NuoBiT Solutions - Kilian Niubo <kniubo@nuobit.com>
# Copyright 2026 NuoBiT Solutions - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl)

{
    "name": "Website Sale Variant",
    "version": "14.0.0.1.2",
    "author": "NuoBiT Solutions, S.L.",
    "license": "AGPL-3",
    "category": "Website",
    "website": "https://github.com/NuoBiT/odoo-addons",
    "depends": [
        "website_sale",
    ],
    "data": [
        "views/product_template.xml",
        "views/product_product.xml",
    ],
    "post_init_hook": "post_init_hook",
}
