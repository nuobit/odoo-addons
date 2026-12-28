# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models


class StockProductionLot(models.Model):
    """The field that another module adds to archive the lots."""

    _inherit = "stock.production.lot"

    active = fields.Boolean(default=True)
