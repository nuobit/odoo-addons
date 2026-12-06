# Copyright NuoBiT Solutions - Kilian Niubo <kniubo@nuobit.com>
# Copyright 2025 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl)

from odoo import api, fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    is_published = fields.Boolean(
        string="Product published",
        compute="_compute_template_is_published",
        inverse="_inverse_template_is_published",
        store=True,
        readonly=False,
        # Computed from the variants: without the default the website gives it,
        # which would add is_published False to a creation that gives only
        # website_published True
        default=None,
    )
    button_is_published = fields.Boolean(
        string="Button product published",
        related="is_published",
    )

    @api.depends("product_variant_ids.variant_is_published")
    def _compute_template_is_published(self):
        for rec in self:
            published_variants = rec._origin.product_variant_ids.filtered(
                lambda x: x.variant_is_published
            )
            rec.is_published = bool(published_variants)

    def _inverse_template_is_published(self):
        for rec in self:
            rec.product_variant_ids.variant_is_published = rec.is_published

    @api.model_create_multi
    def create(self, vals_list):
        # The variants Odoo creates with the product see this key
        templates = super(
            ProductTemplate,
            self.with_context(website_sale_variant_template_creation=True),
        ).create(vals_list)
        # The products returned leave the key behind, and nothing else
        context = dict(templates.env.context)
        context.pop("website_sale_variant_template_creation", None)
        return templates.with_context(context)
