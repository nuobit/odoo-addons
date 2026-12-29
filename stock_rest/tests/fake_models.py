# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models


class StockPicking(models.Model):
    """Another module that asks the user something before doing the transfer."""

    _inherit = "stock.picking"

    def _pre_action_done_hook(self):
        return {"type": "ir.actions.act_window"}
