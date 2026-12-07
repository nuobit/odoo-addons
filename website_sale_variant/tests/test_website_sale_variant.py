# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl)

from odoo.tests import Form, common


class TestWebsiteSaleVariant(common.TransactionCase):
    def setUp(self):
        super().setUp()
        self.attribute = self.env["product.attribute"].create(
            {
                "name": "Test size",
                "value_ids": [(0, 0, {"name": "S"}), (0, 0, {"name": "M"})],
            }
        )
        self.attribute_line_vals = [
            (
                0,
                0,
                {
                    "attribute_id": self.attribute.id,
                    "value_ids": [(6, 0, self.attribute.value_ids.ids)],
                },
            )
        ]

    def test_template_created_published_is_published(self):
        template = self.env["product.template"].create(
            {"name": "Test product", "is_published": True}
        )
        self.assertTrue(template.is_published)
        self.assertTrue(template.product_variant_ids.variant_is_published)

    def test_template_created_published_publishes_all_variants(self):
        template = self.env["product.template"].create(
            {
                "name": "Test product",
                "is_published": True,
                "attribute_line_ids": self.attribute_line_vals,
            }
        )
        self.assertTrue(template.is_published)
        self.assertEqual(
            template.product_variant_ids.mapped("variant_is_published"), [True, True]
        )

    def test_template_created_published_from_form_is_published(self):
        template_form = Form(self.env["product.template"])
        template_form.name = "Test product"
        template_form.is_published = True
        template = template_form.save()
        self.assertTrue(template.is_published)
        self.assertTrue(template.product_variant_ids.variant_is_published)

    def test_template_created_unpublished_is_not_published(self):
        template = self.env["product.template"].create(
            {
                "name": "Test product",
                "is_published": False,
                "attribute_line_ids": self.attribute_line_vals,
            }
        )
        self.assertFalse(template.is_published)
        self.assertEqual(
            template.product_variant_ids.mapped("variant_is_published"), [False, False]
        )

    def test_template_created_without_published_is_not_published(self):
        template = self.env["product.template"].create({"name": "Test product"})
        self.assertFalse(template.is_published)
        self.assertFalse(template.product_variant_ids.variant_is_published)

    def test_template_published_after_creation_publishes_all_variants(self):
        template = self.env["product.template"].create(
            {"name": "Test product", "attribute_line_ids": self.attribute_line_vals}
        )
        template.is_published = True
        self.assertTrue(template.is_published)
        self.assertEqual(
            template.product_variant_ids.mapped("variant_is_published"), [True, True]
        )

    def test_template_unpublished_after_creation_unpublishes_all_variants(self):
        template = self.env["product.template"].create(
            {"name": "Test product", "attribute_line_ids": self.attribute_line_vals}
        )
        template.is_published = True
        template.is_published = False
        self.assertFalse(template.is_published)
        self.assertEqual(
            template.product_variant_ids.mapped("variant_is_published"), [False, False]
        )

    def test_website_publish_button_publishes_template(self):
        template = self.env["product.template"].create({"name": "Test product"})
        template.website_publish_button()
        self.assertTrue(template.is_published)
        self.assertTrue(template.product_variant_ids.variant_is_published)

    def test_variant_published_publishes_its_template(self):
        template = self.env["product.template"].create(
            {"name": "Test product", "attribute_line_ids": self.attribute_line_vals}
        )
        variant_1, variant_2 = template.product_variant_ids
        variant_1.variant_is_published = True
        self.assertTrue(template.is_published)
        self.assertFalse(variant_2.variant_is_published)

    def test_copy_of_published_template_is_not_published(self):
        template = self.env["product.template"].create(
            {"name": "Test product", "attribute_line_ids": self.attribute_line_vals}
        )
        template.is_published = True
        template_copy = template.copy()
        self.assertFalse(template_copy.is_published)
        self.assertFalse(
            template_copy.product_variant_ids.filtered("variant_is_published")
        )
