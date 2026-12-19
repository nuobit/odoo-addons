# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).

from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    trade_name = fields.Char(
        help="The name its customers know the company by, when it differs from "
        "its legal name.",
    )

    def _get_trade_name_or_name(self):
        """The name the company shows its customers: its trade name, or its
        name while it has none."""
        self.ensure_one()
        # An empty Char field reads False: this is the one place that decides
        # that it means «no trade name»
        return self.trade_name or self.name
