# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from itertools import groupby

from odoo import _, api, models
from odoo.exceptions import ValidationError

EXPIRY_DATES = ("expiration_date", "use_date", "removal_date", "alert_date")


class StockProductionLot(models.Model):
    _inherit = "stock.production.lot"

    def _get_dates(self, product_id=None):
        dates = super()._get_dates(product_id=product_id)
        if self.is_generic or self.env.context.get("generic_lot_without_dates"):
            dates.update(dict.fromkeys(EXPIRY_DATES, False))
        return dates

    @api.model_create_multi
    def create(self, vals_list):
        # Odoo fills in the dates that come empty and the constraints run on the
        # result, so the context tells it beforehand which lots take none. A copy
        # calls this on the original lot, whose own mark does not count here.
        model = self.browse()
        lots = model
        for is_generic, group in groupby(
            vals_list, key=lambda vals: bool(vals.get("is_generic"))
        ):
            lots += super(
                StockProductionLot,
                model.with_context(generic_lot_without_dates=is_generic),
            ).create(list(group))
        return lots

    def write(self, vals):
        if vals.get("is_generic"):
            # a date in the values is kept, for the constraint to refuse it
            vals = dict(dict.fromkeys(EXPIRY_DATES, False), **vals)
        return super().write(vals)

    @api.onchange("is_generic")
    def _onchange_is_generic(self):
        if self.is_generic:
            self.update(dict.fromkeys(EXPIRY_DATES, False))

    @api.constrains("removal_date", "is_generic")
    def _check_required_removal_date(self):
        real_lots = self.filtered(lambda lot: not lot.is_generic)
        return super(StockProductionLot, real_lots)._check_required_removal_date()

    @api.constrains("is_generic", *EXPIRY_DATES)
    def _check_generic_lot_dates(self):
        for lot in self.filtered("is_generic"):
            if any(lot[date] for date in EXPIRY_DATES):
                raise ValidationError(
                    _(
                        "Lot %(lot)s of %(product)s is generic and cannot have dates. "
                        "Leave its expiration, best before, removal and alert dates "
                        "empty.",
                        lot=lot.name,
                        product=lot.product_id.display_name,
                    )
                )
