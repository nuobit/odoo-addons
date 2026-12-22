# Copyright NuoBiT Solutions - Kilian Niubo <kniubo@nuobit.com>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl)

{
    "name": "Web notebook wrap",
    "summary": "Wrap the tabs of notebooks onto more lines instead of scrolling",
    "author": "NuoBiT Solutions SL",
    "category": "Reporting",
    "version": "19.0.1.0.0",
    "license": "AGPL-3",
    "website": "https://github.com/nuobit/odoo-addons",
    "external_dependencies": {
        "python": [],
    },
    "depends": [
        "base",
        "web",
    ],
    "data": [],
    "assets": {
        "web.assets_backend": [
            "web_notebook_wrap/static/src/core/**/*",
        ],
        "web.assets_unit_tests": [
            "web_notebook_wrap/static/tests/**/*.test.js",
        ],
    },
}
