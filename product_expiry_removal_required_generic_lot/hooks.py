# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import SUPERUSER_ID, api

from .models.stock_production_lot import EXPIRY_DATES


def post_init_hook(cr, registry):
    """Empty the dates of the lots marked as generic before this module."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    lots = (
        env["stock.production.lot"]
        .with_context(active_test=False)
        .search([("is_generic", "=", True)])
    )
    lots.write(dict.fromkeys(EXPIRY_DATES, False))
