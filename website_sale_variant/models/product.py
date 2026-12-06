# Copyright NuoBiT Solutions - Kilian Niubo <kniubo@nuobit.com>
# Copyright 2025 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl)

from odoo import api, fields, models


class ProductProduct(models.Model):
    _inherit = "product.product"

    variant_is_published = fields.Boolean(
        string="Variant published",
        help="Indicates if this specific variant is published on the website",
        compute="_compute_variant_is_published",
        store=True,
        readonly=False,
    )

    # This compute without depends is used to compute the field on install,
    # but it's set and updated on template_is_published with inverse
    def _compute_variant_is_published(self):
        for rec in self:
            rec.variant_is_published = rec.product_tmpl_id.is_published

    @api.model_create_multi
    def create(self, vals_list):
        # Copies: the values given stay as they were
        vals_list = [dict(vals) for vals in vals_list]
        for vals in vals_list:
            # Its product: the one in its values, else the one its context
            # names, which Odoo gives it
            template_id = (
                vals["product_tmpl_id"]
                if "product_tmpl_id" in vals
                else self.default_get(["product_tmpl_id"]).get("product_tmpl_id")
            )
            if not template_id:
                # It creates its product from these same values: Published
                # given for the product, by either of its names, is its own
                published = vals.get("is_published", vals.get("website_published"))
                if published is not None:
                    vals.setdefault("variant_is_published", published)
            else:
                # Its product's creation makes it: the product's Published,
                # when the product has no attributes. Published given here for
                # the product, nested in the product's own values, is this
                # variant's: written on the product now, it would find no
                # variant to take it. A variant made later takes nothing from
                # its product
                if self.env.context.get("website_sale_variant_template_creation"):
                    template = self.env["product.template"].browse(template_id)
                    if not template.attribute_line_ids:
                        published = vals.pop("website_published", template.is_published)
                        published = vals.pop("is_published", published)
                        vals.setdefault("variant_is_published", published)
        return super().create(vals_list)
