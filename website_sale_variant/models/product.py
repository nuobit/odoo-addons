# Copyright NuoBiT Solutions - Kilian Niubo <kniubo@nuobit.com>
# Copyright 2025 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl)

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class ProductProduct(models.Model):
    _inherit = "product.product"

    variant_is_published = fields.Boolean(
        string="Variant published",
        help="Indicates if this specific variant is published on the website",
    )

    @api.constrains("active")
    def _check_archived_variant_is_unpublished(self):
        # Archiving a product archives every one of its variants
        variants = self.filtered(lambda x: x.variant_is_published and not x.active)
        if variants:
            raise ValidationError(
                _(
                    "Published products cannot be archived. Untick Published "
                    "first on: %s"
                )
                % ", ".join(variants.mapped("display_name"))
            )

    @api.constrains("active", "variant_is_published", "product_tmpl_id")
    def _check_published_variant_is_unarchived(self):
        # A variant can be active under an archived product: Odoo leaves it so
        # when the product's attributes are edited, and a write can unarchive
        # one that an older version left archived with the box ticked
        variants = self.filtered(lambda x: x.variant_is_published)
        templates = variants.product_tmpl_id.filtered(lambda x: not x.active)
        if templates:
            raise ValidationError(
                _("Archived products cannot be published. Unarchive first: %s")
                % ", ".join(templates.mapped("display_name"))
            )
        archived_variants = variants.filtered(lambda x: not x.active)
        if archived_variants:
            raise ValidationError(
                _("Archived variants cannot be published. Unarchive first: %s")
                % ", ".join(archived_variants.mapped("display_name"))
            )

    @api.model_create_multi
    def create(self, vals_list):
        # Copies: the values given stay as they were
        vals_list = [dict(vals) for vals in vals_list]
        for vals in vals_list:
            self.env["product.template"]._check_one_published_value(vals)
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

    def write(self, values):
        self.env["product.template"]._check_one_published_value(values)
        return super().write(values)
