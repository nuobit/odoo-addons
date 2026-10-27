# Copyright NuoBiT Solutions - Eric Antones <eantones@nuobit.com>
# Copyright 2025 NuoBiT Solutions - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl)

from odoo import fields, models


class StockPutawayRule(models.Model):
    _inherit = "stock.putaway.rule"

    exclude_internal_operations = fields.Boolean(
        string="Exclude internal operations", default=False
    )

    def _excluded_picking_types(self):
        return ["internal"]

    def _get_putaway_location(
        self, product, quantity=0, package=None, packaging=None, qty_by_location=None
    ):
        picking_type_code = self.env.context.get("stock_picking_type_code", False)
        excluded_picking_types = self._excluded_picking_types()
        # all the rules are the destination's, since the only caller is
        # stock.location._get_putaway_strategy; a view destination keeps them,
        # as without a putaway it sends the line to its first internal location
        exclusion_applies = (
            picking_type_code in excluded_picking_types
            and self.location_in_id.usage != "view"
        )
        # the matching rules come most specific first: the first one decides
        if exclusion_applies and self[:1].exclude_internal_operations:
            return self.env["stock.location"]
        # a later rule only takes over when the earlier locations cannot take
        # the product, and never one that excludes the operation
        rules = (
            self.filtered(lambda rule: not rule.exclude_internal_operations)
            if exclusion_applies
            else self
        )
        return super(StockPutawayRule, rules)._get_putaway_location(
            product, quantity, package, packaging, qty_by_location
        )
