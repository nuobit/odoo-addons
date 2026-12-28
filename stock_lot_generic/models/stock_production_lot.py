# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class StockProductionLot(models.Model):
    _inherit = "stock.production.lot"

    tracking = fields.Selection(related="product_id.tracking")
    is_generic = fields.Boolean(
        string="Generic Lot",
        copy=False,
        help="This lot stands in for the real one when nobody has said which it is, "
        "so it holds units of many real lots. "
        "Each product can have only one generic lot per company.",
    )

    @api.constrains("is_generic", "product_id")
    def _check_generic_lot_tracking(self):
        for lot in self.filtered("is_generic"):
            if lot.product_id.tracking != "lot":
                raise ValidationError(
                    _(
                        "Product %s is not tracked by lots: "
                        "it cannot have a generic lot.",
                        lot.product_id.display_name,
                    )
                )

    @api.constrains("is_generic", "product_id", "company_id")
    def _check_generic_lot_unique(self):
        for lot in self.filtered("is_generic"):
            other_lots = self.with_context(active_test=False).search(
                [
                    ("id", "!=", lot.id),
                    ("is_generic", "=", True),
                    ("product_id", "=", lot.product_id.id),
                    ("company_id", "=", lot.company_id.id),
                ]
            )
            if other_lots:
                raise ValidationError(
                    _(
                        "Product %(product)s already has a generic lot in "
                        "%(company)s: %(lots)s. Each product can have only one "
                        "per company, archived lots included.",
                        product=lot.product_id.display_name,
                        company=lot.company_id.display_name,
                        lots=", ".join(other_lots.mapped("display_name")),
                    )
                )
