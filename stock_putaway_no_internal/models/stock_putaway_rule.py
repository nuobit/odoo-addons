# Copyright NuoBiT Solutions - Eric Antones <eantones@nuobit.com>
# Copyright 2025-2026 NuoBiT Solutions - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl)

from itertools import takewhile

from odoo import fields, models


class StockPutawayRule(models.Model):
    _inherit = "stock.putaway.rule"

    exclude_internal_operations = fields.Boolean(
        string="Exclude internal operations", default=False
    )

    def _excluded_picking_types(self):
        return ["internal"]

    def _excludes_operation(self, picking_type_code):
        self.ensure_one()
        # the rule of a view destination ignores the flag: without a putaway,
        # the line would go to the first internal location of the view
        return (
            self.exclude_internal_operations
            and picking_type_code in self._excluded_picking_types()
            and self.location_in_id.usage != "view"
        )

    def _get_putaway_location(
        self, product, quantity=0, package=None, packaging=None, qty_by_location=None
    ):
        picking_type_code = self.env.context.get("stock_picking_type_code", False)
        # the matching rules come most specific first, and the first one that
        # excludes the operation ends the search: only the rules before it can
        # still place the product
        rules = self.env["stock.putaway.rule"].concat(
            *takewhile(
                lambda rule: not rule._excludes_operation(picking_type_code), self
            )
        )
        return super(StockPutawayRule, rules)._get_putaway_location(
            product, quantity, package, packaging, qty_by_location
        )
