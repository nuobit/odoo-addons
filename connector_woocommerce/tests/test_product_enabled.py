# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.exceptions import ValidationError
from odoo.tests import Form

from .common import WooCommerceCase


class TestProductEnabled(WooCommerceCase):
    """The WooCommerce check is the user's decision alone: publishing a product
    never sets it, nor the check its publication, and a product already in the
    shop keeps it."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))

    # The check and the publication are independent

    def test_publishing_a_template_leaves_woocommerce_unticked(self):
        template = self.env["product.template"].create(
            {"name": "Product without variants", "woocommerce_enabled": False}
        )
        self.assertFalse(template.woocommerce_enabled)
        template.is_published = True
        self.assertFalse(template.woocommerce_enabled)

    def test_unpublishing_a_template_leaves_woocommerce_ticked(self):
        template = self._create_template("WooCommerce simple product")
        template.is_published = True
        self.assertTrue(template.woocommerce_enabled)
        template.is_published = False
        self.assertTrue(template.woocommerce_enabled)

    def _create_template_with_colors(self, woocommerce_enabled):
        attribute = self.env["product.attribute"].create({"name": "Color"})
        values = self.env["product.attribute.value"].create(
            [
                {"name": "Red", "attribute_id": attribute.id},
                {"name": "Blue", "attribute_id": attribute.id},
            ]
        )
        return self.env["product.template"].create(
            {
                "name": "Product with colors",
                "woocommerce_enabled": woocommerce_enabled,
                "attribute_line_ids": [
                    (
                        0,
                        0,
                        {
                            "attribute_id": attribute.id,
                            "value_ids": [(6, 0, values.ids)],
                        },
                    ),
                ],
            }
        )

    def test_publishing_a_variant_leaves_woocommerce_unticked(self):
        template = self._create_template_with_colors(woocommerce_enabled=False)
        self.assertFalse(template.woocommerce_enabled)
        self._variant(template, "Red").variant_is_published = True
        self.assertFalse(template.woocommerce_enabled)

    def test_unpublishing_a_variant_leaves_woocommerce_ticked(self):
        template = self._create_template_with_colors(woocommerce_enabled=True)
        red = self._variant(template, "Red")
        red.variant_is_published = True
        self.assertTrue(template.woocommerce_enabled)
        red.variant_is_published = False
        self.assertTrue(template.woocommerce_enabled)

    def test_ticking_woocommerce_leaves_the_template_unpublished(self):
        template = self.env["product.template"].create(
            {"name": "Product without variants", "woocommerce_enabled": False}
        )
        self.assertFalse(template.is_published)
        template.woocommerce_enabled = True
        self.assertFalse(template.is_published)

    def test_unticking_woocommerce_leaves_the_template_published(self):
        template = self._create_template("WooCommerce simple product")
        template.is_published = True
        self.assertTrue(template.is_published)
        template.woocommerce_enabled = False
        self.assertTrue(template.is_published)

    # Duplication

    def test_copy_of_a_template_with_woocommerce_ticked_has_it_unticked(self):
        template = self._create_template("WooCommerce simple product")
        self.assertTrue(template.woocommerce_enabled)
        copy = template.copy()
        self.assertFalse(copy.woocommerce_enabled)

    # A template created with Published ticked

    def test_template_created_published_by_import_has_woocommerce_unticked(self):
        result = self.env["product.template"].load(
            ["name", "is_published"], [["Imported product", "True"]]
        )
        template = self.env["product.template"].browse(result["ids"])
        self.assertTrue(template.is_published)
        self.assertFalse(template.woocommerce_enabled)

    def test_template_created_published_by_create_has_woocommerce_unticked(self):
        template = self.env["product.template"].create(
            {"name": "Product created by code", "is_published": True}
        )
        self.assertTrue(template.is_published)
        self.assertFalse(template.woocommerce_enabled)

    def test_template_created_published_from_the_form_has_woocommerce_unticked(
        self,
    ):
        form = Form(
            self.env["product.template"], view="product.product_template_only_form_view"
        )
        form.name = "Product created from the form"
        # product_default_code_mandatory, which CI installs with every module of
        # the repository, makes the internal reference required on this form
        form.default_code = "REF"
        form.is_published = True
        template = form.save()
        self.assertTrue(template.is_published)
        self.assertFalse(template.woocommerce_enabled)

    # A template already in the shop

    def test_bound_template_shows_woocommerce_read_only(self):
        template = self._create_template("WooCommerce bound product", 2001)
        form = Form(template, view="product.product_template_only_form_view")
        self.assertTrue(form.woocommerce_enabled)
        with self.assertRaisesRegex(
            AssertionError, "can't write on readonly field 'woocommerce_enabled'"
        ):
            form.woocommerce_enabled = False

    def test_bound_template_refuses_unticking_woocommerce_by_write(self):
        template = self._create_template("WooCommerce bound product", 2001)
        with self.assertRaises(ValidationError) as error:
            template.write({"woocommerce_enabled": False})
        self.assertEqual(
            error.exception.args[0],
            "The product 'WooCommerce bound product' is already in WooCommerce, "
            "so it must stay synchronized: to hide it in the shop, untick Published "
            "on the product, or on its variants if it has any.",
        )

    def test_bound_template_refuses_unticking_woocommerce_by_import(self):
        template = self._create_template("WooCommerce bound product", 2001)
        result = self.env["product.template"].load(
            [".id", "woocommerce_enabled"], [[str(template.id), "False"]]
        )
        self.assertFalse(result["ids"])
        self.assertEqual(
            result["messages"][0]["message"],
            "The product 'WooCommerce bound product' is already in WooCommerce, "
            "so it must stay synchronized: to hide it in the shop, untick Published "
            "on the product, or on its variants if it has any.",
        )

    def test_archived_bound_template_refuses_unticking_woocommerce(self):
        template = self._create_template("WooCommerce bound product", 2001)
        template.action_archive()
        with self.assertRaises(ValidationError) as error:
            template.write({"woocommerce_enabled": False})
        self.assertEqual(
            error.exception.args[0],
            "The product 'WooCommerce bound product' is already in WooCommerce, "
            "so it must stay synchronized: to hide it in the shop, untick Published "
            "on the product, or on its variants if it has any.",
        )

    def test_unticking_woocommerce_on_a_template_without_binding_passes(self):
        template = self._create_template("WooCommerce unbound product")
        template.write({"woocommerce_enabled": False})
        self.assertFalse(template.woocommerce_enabled)

    def test_ticking_woocommerce_on_a_bound_template_passes(self):
        template = self._create_template("WooCommerce product bound unticked")
        template.woocommerce_enabled = False
        self.env["woocommerce.product.template"].create(
            self._template_binding_values(template, 2001)
        )
        template.write({"woocommerce_enabled": True})
        self.assertTrue(template.woocommerce_enabled)
