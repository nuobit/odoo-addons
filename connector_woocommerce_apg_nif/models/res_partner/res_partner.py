# Copyright NuoBiT Solutions - Kilian Niubo <kniubo@nuobit.com>
# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl)

import re

from odoo import api, fields, models


class Partner(models.Model):
    _inherit = "res.partner"

    woocommerce_nif = fields.Char(
        string="WooCommerce NIF",
        compute="_compute_woocommerce_nif",
        store=True,
        index=True,
        help="The Tax ID in upper case, without spaces, dots or dashes: the "
        "WooCommerce import finds a customer by it, whatever form its Tax ID was "
        "typed in.",
    )

    @api.depends("vat")
    def _compute_woocommerce_nif(self):
        for rec in self:
            compact = re.sub("[^A-Z0-9]", "", rec.vat.upper()) if rec.vat else ""
            rec.woocommerce_nif = compact or False

    def _get_hash_fields(self):
        hash_fields = super()._get_hash_fields()
        return hash_fields + ["vat"]

    @api.depends("vat")
    def _compute_address_hash(self):
        super()._compute_address_hash()

    def _set_values_hash(self):
        for rec in self:
            values = super()._set_values_hash()
            values.append(rec.vat or None)
            return values
