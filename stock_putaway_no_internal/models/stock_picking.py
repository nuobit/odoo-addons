# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models


class StockPicking(models.Model):
    _inherit = "stock.picking"

    def _put_in_pack(self, move_line_ids):
        picking_type = (
            move_line_ids.move_id.picking_type_id
            or move_line_ids.picking_id.picking_type_id
        )
        # Odoo looks the putaway up again, with no operation type, only for a
        # line that goes alone into the pack
        return super()._put_in_pack(
            move_line_ids.with_context(stock_picking_type_code=picking_type.code)
            if len(move_line_ids) == 1
            else move_line_ids
        )
