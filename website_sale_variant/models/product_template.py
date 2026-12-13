# Copyright NuoBiT Solutions - Kilian Niubo <kniubo@nuobit.com>
# Copyright 2025 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl)

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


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

    def _get_active_variants(self):
        # An archived variant never counts, whatever the caller's context says
        return self.with_context(active_test=True).product_variant_ids

    def _get_published_variants(self):
        return self._get_active_variants().filtered(lambda x: x.variant_is_published)

    @api.depends(
        "product_variant_ids.active", "product_variant_ids.variant_is_published"
    )
    def _compute_template_is_published(self):
        for rec in self:
            rec.is_published = bool(rec._origin._get_published_variants())

    def _inverse_template_is_published(self):
        for rec in self:
            if rec.attribute_line_ids:
                if rec.is_published != bool(rec._get_published_variants()):
                    raise UserError(
                        _(
                            "The product '%s' has variants, so it is published "
                            "from them: tick Published on the variants you want "
                            "to show and untick it on the others."
                        )
                        % rec.display_name
                    )
            else:
                # Its box is its variant's, the archived one when it has no
                # active one; on an archived product, either refuses the tick
                variants = rec._get_active_variants()
                if not variants:
                    variants = rec.with_context(active_test=False).product_variant_ids
                variants.variant_is_published = rec.is_published

    def _get_archived_published_without_variants(self):
        # A product with no variant at all, archived ones included, has no
        # variant to refuse its archiving or its tick: it refuses them itself
        return self.filtered(
            lambda x: x.is_published
            and not x.active
            and not x.with_context(active_test=False).product_variant_ids
        )

    @api.constrains("active")
    def _check_archived_template_is_unpublished(self):
        templates = self._get_archived_published_without_variants()
        if templates:
            raise ValidationError(
                _(
                    "Published products cannot be archived. Untick Published "
                    "first on: %s"
                )
                % ", ".join(templates.mapped("display_name"))
            )

    @api.constrains("is_published")
    def _check_published_template_is_unarchived(self):
        templates = self._get_archived_published_without_variants()
        if templates:
            raise ValidationError(
                _("Archived products cannot be published. Unarchive first: %s")
                % ", ".join(templates.mapped("display_name"))
            )

    @api.model
    def _check_one_published_value(self, vals):
        # The website gives the box a second name, website_published, and Odoo
        # stores the two one after the other: the product and its variants
        # could end with different values
        names = ("is_published", "website_published")
        if len({bool(vals[name]) for name in names if name in vals}) > 1:
            raise UserError(
                _(
                    "Product published and Visible on current website are the same "
                    "box, and here they have different values. Give only one of "
                    "them, or the same value to both."
                )
            )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._check_one_published_value(vals)
        # The variants Odoo creates with the product see this key
        templates = super(
            ProductTemplate,
            self.with_context(website_sale_variant_template_creation=True),
        ).create(vals_list)
        # The products returned leave the key behind, and nothing else; only a
        # whole context can drop a key, so the copy without it replaces it
        context = dict(templates.env.context)
        context.pop("website_sale_variant_template_creation", None)
        return templates.with_context(context)  # pylint: disable=context-overridden

    def write(self, vals):
        self._check_one_published_value(vals)
        return super().write(vals)
