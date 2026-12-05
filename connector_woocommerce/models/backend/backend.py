# Copyright NuoBiT Solutions - Kilian Niubo <kniubo@nuobit.com>
# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import logging

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)

MAIN_IMAGE_SELECTION = [
    ("no", "Don't use main image"),
    ("first", "Use main image as first image"),
    ("last", "Use main image as last image"),
]


class WooCommerceBackend(models.Model):
    _name = "woocommerce.backend"
    _inherit = "connector.extension.backend"
    _description = "WooCommerce Backend"
    _check_company_auto = True

    url = fields.Char(
        help="WooCommerce URL",
        required=True,
    )
    consumer_key = fields.Char(
        help="WooCommerce Consumer Key",
        required=True,
    )
    consumer_secret = fields.Char(
        required=True,
    )
    payment_mode_ids = fields.One2many(
        comodel_name="woocommerce.backend.payment.mode",
        inverse_name="backend_id",
        string="Payment Mode",
    )
    tax_map_ids = fields.One2many(
        comodel_name="woocommerce.backend.account.tax",
        inverse_name="backend_id",
        string="Tax Mapping",
    )
    tax_class_ids = fields.One2many(
        comodel_name="woocommerce.backend.tax.class",
        inverse_name="backend_id",
        string="Tax Class",
    )
    shipping_product_id = fields.Many2one(
        comodel_name="product.product",
    )

    def _get_export_eta(self, record):
        self.ensure_one()
        return 0

    page_size = fields.Integer(
        help="Number of records to fetch at a time. Max: 100",
    )

    @api.constrains("page_size")
    def _check_page_size(self):
        for rec in self:
            if rec.page_size > 100:
                raise ValidationError(_("Page size must be less than 100"))

    language_id = fields.Many2one(
        comodel_name="res.lang",
        string="Language",
        required=True,
    )
    client_order_ref_prefix = fields.Char(
        string="Client Order Reference Prefix",
        help="Prefix to add to the client order reference",
        required=True,
    )
    verify_ssl = fields.Boolean(
        default=True,
    )
    discount_pricelist_id = fields.Many2one(
        comodel_name="product.pricelist",
        check_company=True,
        help="Its rules give the sale prices exported to WooCommerce, and the "
        "orders imported from WooCommerce and the customers the import creates "
        "get it as their pricelist.",
    )
    salesperson_id = fields.Many2one(
        comodel_name="res.users",
        check_company=True,
        domain="[('share', '=', False), ('company_ids', 'in', [company_id])]",
        help="The salesperson of the orders imported from WooCommerce and of "
        "the customers the import creates.",
    )

    @api.constrains("salesperson_id")
    def _check_salesperson_id(self):
        for rec in self:
            if rec.salesperson_id.share:
                raise ValidationError(
                    _(
                        "The salesperson of the orders imported from WooCommerce "
                        "must be an internal user; %s is not one."
                    )
                    % rec.salesperson_id.name
                )

    payment_term_id = fields.Many2one(
        comodel_name="account.payment.term",
        string="Payment Terms",
        check_company=True,
        help="The payment terms of the orders imported from WooCommerce and of "
        "the customers the import creates.",
    )
    wordpress_backend_id = fields.Many2one(
        comodel_name="wordpress.backend",
    )
    use_main_product_image = fields.Selection(
        selection=MAIN_IMAGE_SELECTION,
        string="Template Main Image",
        default="first",
        help="Include or exclude the template's main image in its image list.",
    )
    use_main_product_variant_image = fields.Selection(
        selection=MAIN_IMAGE_SELECTION,
        string="Variant Main Image",
        default="first",
        help="Include or exclude each variant's main image in its own image list.",
    )
    export_product_tmpl_since_date = fields.Datetime(
        string="Export Product Templates Since",
    )
    export_products_since_date = fields.Datetime(
        string="Export Products Since",
    )
    export_sale_orders_since_date = fields.Datetime(
        string="Export Sale Orders Since",
    )
    export_product_public_category_since_date = fields.Datetime(
        string="Export Product public category Since",
    )
    export_product_attribute_since_date = fields.Datetime(
        string="Export Product attributes Since",
    )
    export_product_attribute_value_since_date = fields.Datetime(
        string="Export Product attribute values Since",
    )
    export_product_attachment_since_date = fields.Datetime(
        string="Export Product Attachment Since",
    )
    import_sale_order_since_date = fields.Datetime(
        string="Import Sale Order Since",
    )
    stock_location_ids = fields.Many2many(
        string="Locations",
        comodel_name="stock.location",
        readonly=False,
        required=True,
        domain="[('usage', 'in', ['internal','view'])]",
    )

    def write(self, values):
        result = super().write(values)
        if "discount_pricelist_id" in values:
            variants = (
                self.env["product.product"]
                .with_context(active_test=False)
                .search(
                    [
                        "|",
                        ("woocommerce_bind_ids.backend_id", "in", self.ids),
                        (
                            "product_tmpl_id.woocommerce_bind_ids.backend_id",
                            "in",
                            self.ids,
                        ),
                    ]
                )
            )
            variants._woocommerce_touch()
        return result

    def export_product_tmpl_since(self):
        self.env.user.company_id = self.company_id
        for rec in self:
            since_date = fields.Datetime.from_string(rec.export_product_tmpl_since_date)
            until_date = fields.Datetime.now()
            # Without a cursor the batch exports everything: nothing to mark.
            if since_date:
                pricelist = rec.discount_pricelist_id
                variants = pricelist._get_woocommerce_transition_variants(
                    since_date, until_date
                )
                variants.product_tmpl_id.woocommerce_write_date = until_date
            self.env["woocommerce.product.template"].export_product_tmpl_since(
                backend_record=rec, since_date=since_date
            )
            rec.export_product_tmpl_since_date = until_date

    def export_products_since(self):
        self.env.user.company_id = self.company_id
        for rec in self:
            since_date = fields.Datetime.from_string(rec.export_products_since_date)
            until_date = fields.Datetime.now()
            # Without a cursor the batch exports everything: nothing to mark.
            if since_date:
                pricelist = rec.discount_pricelist_id
                variants = pricelist._get_woocommerce_transition_variants(
                    since_date, until_date
                )
                variants.woocommerce_write_date = until_date
            self.env["woocommerce.product.product"].export_products_since(
                backend_record=rec, since_date=since_date
            )
            rec.export_products_since_date = until_date

    def export_sale_orders_since(self):
        self.env.user.company_id = self.company_id
        for rec in self:
            since_date = fields.Datetime.from_string(rec.export_sale_orders_since_date)
            rec.export_sale_orders_since_date = fields.Datetime.now()
            self.env["woocommerce.sale.order"].export_sale_orders_since(
                backend_record=rec, since_date=since_date
            )

    def export_product_public_category_since(self):
        self.env.user.company_id = self.company_id
        for rec in self:
            since_date = fields.Datetime.from_string(
                rec.export_product_public_category_since_date
            )
            rec.export_product_public_category_since_date = fields.Datetime.now()
            self.env[
                "woocommerce.product.public.category"
            ].export_product_public_category_since(
                backend_record=rec, since_date=since_date
            )

    def export_product_attribute_since(self):
        self.env.user.company_id = self.company_id
        for rec in self:
            since_date = fields.Datetime.from_string(
                rec.export_product_attribute_since_date
            )
            rec.export_product_attribute_since_date = fields.Datetime.now()
            self.env["woocommerce.product.attribute"].export_product_attribute_since(
                backend_record=rec, since_date=since_date
            )

    def export_product_attribute_value_since(self):
        self.env.user.company_id = self.company_id
        for rec in self:
            since_date = fields.Datetime.from_string(
                rec.export_product_attribute_value_since_date
            )
            rec.export_product_attribute_value_since_date = fields.Datetime.now()
            self.env[
                "woocommerce.product.attribute.value"
            ].export_product_attribute_value_since(
                backend_record=rec, since_date=since_date
            )

    def export_product_attachment_since(self):
        self.env.user.company_id = self.company_id
        for rec in self:
            since_date = fields.Datetime.from_string(
                rec.export_product_attachment_since_date
            )
            rec.export_product_attachment_since_date = fields.Datetime.now()
            self.env["wordpress.ir.attachment"].export_product_attachment_since(
                backend_record=rec, since_date=since_date
            )

    def import_sale_orders_since(self):
        self.env.user.company_id = self.company_id
        for rec in self:
            since_date = fields.Datetime.from_string(rec.import_sale_order_since_date)
            rec.import_sale_order_since_date = fields.Datetime.now()
            self.env["woocommerce.sale.order"].import_sale_orders_since(
                backend_record=rec, since_date=since_date
            )

    # scheduler
    @api.model
    def _scheduler_export_products(self):
        for backend in self.env[self._name].search([("state", "=", "validated")]):
            backend.export_products_since()

    # scheduler
    @api.model
    def _scheduler_export_product_tmpl(self):
        for backend in self.env[self._name].search([("state", "=", "validated")]):
            backend.export_product_tmpl_since()

    @api.model
    def _scheduler_export_sale_orders(self):
        for backend in self.env[self._name].search([("state", "=", "validated")]):
            backend.export_sale_orders_since()

    @api.model
    def _scheduler_import_sale_orders(self):
        for backend in self.env[self._name].search([("state", "=", "validated")]):
            backend.import_sale_orders_since()

    @api.model
    def _scheduler_export_product_public_category(self):
        for backend in self.env[self._name].search([("state", "=", "validated")]):
            backend.export_product_public_category_since()

    @api.model
    def _scheduler_export_product_attribute(self):
        for backend in self.env[self._name].search([("state", "=", "validated")]):
            backend.export_product_attribute_since()

    @api.model
    def _scheduler_export_product_attribute_value(self):
        for backend in self.env[self._name].search([("state", "=", "validated")]):
            backend.export_product_attribute_value_since()

    @api.model
    def _scheduler_export_product_attachment(self):
        for backend in self.env[self._name].search([("state", "=", "validated")]):
            backend.export_product_attachment_since()

    def _get_payment_mode(self, payment_method):
        """The payment mode of the shop's ``payment_method``, none for an empty
        one. A method the backend does not map is refused."""
        self.ensure_one()
        # The backend maps each shop payment method once at most (SQL unique)
        payment_mode = self.payment_mode_ids.filtered(
            lambda x: x.woocommerce_payment_mode == payment_method
        ).payment_mode_id
        if not payment_mode and payment_method:
            raise ValidationError(
                _("Payment method '%s' is not defined on backend") % payment_method
            )
        return payment_mode
