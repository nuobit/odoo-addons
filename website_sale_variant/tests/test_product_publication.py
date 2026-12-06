# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl)

from unittest.mock import patch

from odoo.tests.common import Form, SavepointCase

from ..models.product_template import ProductTemplate


class TestProductPublication(SavepointCase):
    # Each form that saves a product without variants fills its internal
    # reference: product_default_code_mandatory, which CI installs with every
    # module of the repository, makes it required on those forms

    # A product without variants

    def test_template_created_published_stays_published(self):
        form = Form(
            self.env["product.template"], view="product.product_template_only_form_view"
        )
        form.name = "Product without variants"
        form.default_code = "REF"
        form.is_published = True
        template = form.save()
        self.assertTrue(template.is_published)

    def test_template_created_published_has_a_published_variant(self):
        form = Form(
            self.env["product.template"], view="product.product_template_only_form_view"
        )
        form.name = "Product without variants"
        form.default_code = "REF"
        form.is_published = True
        template = form.save()
        self.assertTrue(template.product_variant_id.variant_is_published)

    def test_template_imported_published_has_a_published_variant(self):
        result = self.env["product.template"].load(
            ["name", "is_published"], [["Product without variants", "True"]]
        )
        template = self.env["product.template"].browse(result["ids"])
        self.assertTrue(template.is_published)
        self.assertTrue(template.product_variant_id.variant_is_published)

    def test_templates_created_together_keep_each_its_published_value(self):
        published, unpublished = self.env["product.template"].create(
            [
                {"name": "Published product", "is_published": True},
                {"name": "Unpublished product", "is_published": False},
            ]
        )
        self.assertTrue(published.is_published)
        self.assertTrue(published.product_variant_id.variant_is_published)
        self.assertFalse(unpublished.is_published)
        variant = unpublished.product_variant_ids.ensure_one()
        self.assertFalse(variant.variant_is_published)

    def test_template_created_with_its_variant_published_stays_published(self):
        template = self.env["product.template"].create(
            {
                "name": "Product without variants",
                "product_variant_ids": [(0, 0, {"variant_is_published": True})],
            }
        )
        variant = template.product_variant_ids.ensure_one()
        self.assertTrue(variant.variant_is_published)
        self.assertTrue(template.is_published)

    def test_template_created_with_published_in_its_nested_variant_stays_published(
        self,
    ):
        # The product's own box, given in the values of its variant
        template = self.env["product.template"].create(
            {
                "name": "Product without variants",
                "product_variant_ids": [(0, 0, {"is_published": True})],
            }
        )
        variant = template.product_variant_ids.ensure_one()
        self.assertTrue(variant.variant_is_published)
        self.assertTrue(template.is_published)

    def test_template_created_with_website_published_in_its_nested_variant_is_published(
        self,
    ):
        template = self.env["product.template"].create(
            {
                "name": "Product without variants",
                "product_variant_ids": [(0, 0, {"website_published": True})],
            }
        )
        variant = template.product_variant_ids.ensure_one()
        self.assertTrue(variant.variant_is_published)
        self.assertTrue(template.is_published)

    def test_template_created_unpublished_keeps_it_over_its_nested_variant_s_value(
        self,
    ):
        template = self.env["product.template"].create(
            {
                "name": "Product without variants",
                "is_published": False,
                "product_variant_ids": [(0, 0, {"is_published": True})],
            }
        )
        variant = template.product_variant_ids.ensure_one()
        self.assertFalse(variant.variant_is_published)
        self.assertFalse(template.is_published)

    def test_template_created_published_on_the_website_stays_published(self):
        template = self.env["product.template"].create(
            {"name": "Product without variants", "website_published": True}
        )
        self.assertTrue(template.is_published)
        self.assertTrue(template.product_variant_id.variant_is_published)

    def test_new_template_gets_no_default_value_for_published(self):
        # A default, the website's False, would join the values of a product
        # created with website_published alone, and the two would be settled in
        # an order that changes from one process to the next: the test above
        # would fail in some runs only
        # A user-defined default that the database may hold is set aside first
        self.env["ir.default"].search(
            [
                ("field_id.model", "=", "product.template"),
                ("field_id.name", "=", "is_published"),
            ]
        ).unlink()
        defaults = self.env["product.template"].default_get(["is_published"])
        self.assertEqual(defaults, {})

    def test_product_created_from_its_variant_and_published_stays_published(self):
        variant = self.env["product.product"].create(
            {"name": "Product without variants", "is_published": True}
        )
        self.assertTrue(variant.variant_is_published)
        self.assertTrue(variant.product_tmpl_id.is_published)

    def test_product_created_from_its_variant_published_on_the_website_stays_published(
        self,
    ):
        variant = self.env["product.product"].create(
            {"name": "Product without variants", "website_published": True}
        )
        self.assertTrue(variant.variant_is_published)
        self.assertTrue(variant.product_tmpl_id.is_published)

    def test_product_created_from_its_published_variant_stays_published(self):
        variant = self.env["product.product"].create(
            {"name": "Product without variants", "variant_is_published": True}
        )
        self.assertTrue(variant.variant_is_published)
        self.assertTrue(variant.product_tmpl_id.is_published)

    def test_product_created_from_its_variant_is_unpublished(self):
        variant = self.env["product.product"].create(
            {"name": "Product without variants"}
        )
        self.assertFalse(variant.variant_is_published)
        self.assertFalse(variant.product_tmpl_id.is_published)

    def test_product_created_from_its_variant_with_an_empty_product_stays_published(
        self,
    ):
        variant = self.env["product.product"].create(
            {
                "name": "Product without variants",
                "product_tmpl_id": False,
                "is_published": True,
            }
        )
        self.assertTrue(variant.variant_is_published)
        self.assertTrue(variant.product_tmpl_id.is_published)

    def test_variant_imported_published_with_an_empty_product_stays_published(self):
        result = self.env["product.product"].load(
            ["name", "product_tmpl_id/.id", "is_published"],
            [["Product without variants", "", "True"]],
        )
        variant = self.env["product.product"].browse(result["ids"])
        self.assertTrue(variant.variant_is_published)
        self.assertTrue(variant.product_tmpl_id.is_published)

    def test_values_given_to_a_variant_s_creation_are_left_as_they_were(self):
        values = {"name": "Product without variants", "is_published": True}
        self.env["product.product"].create(values)
        self.assertEqual(
            values, {"name": "Product without variants", "is_published": True}
        )

    def test_product_created_from_its_variant_takes_the_user_default_of_its_box(self):
        self.env["ir.default"].set("product.product", "variant_is_published", True)
        variant = self.env["product.product"].create(
            {"name": "Product without variants"}
        )
        self.assertTrue(variant.variant_is_published)
        self.assertTrue(variant.product_tmpl_id.is_published)

    def test_product_created_unpublished_from_its_variant_ignores_that_user_default(
        self,
    ):
        self.env["ir.default"].set("product.product", "variant_is_published", True)
        variant = self.env["product.product"].create(
            {"name": "Product without variants", "is_published": False}
        )
        self.assertFalse(variant.variant_is_published)
        self.assertFalse(variant.product_tmpl_id.is_published)

    def test_product_created_from_the_variant_form_published_stays_published(self):
        form = Form(
            self.env["product.product"], view="product.product_normal_form_view"
        )
        form.name = "Product without variants"
        form.default_code = "REF"
        form.variant_is_published = True
        variant = form.save()
        self.assertTrue(variant.variant_is_published)
        self.assertTrue(variant.product_tmpl_id.is_published)

    def test_product_created_from_the_variant_form_is_unpublished(self):
        form = Form(
            self.env["product.product"], view="product.product_normal_form_view"
        )
        form.name = "Product without variants"
        form.default_code = "REF"
        variant = form.save()
        self.assertFalse(variant.variant_is_published)
        self.assertFalse(variant.product_tmpl_id.is_published)

    def test_created_template_does_not_keep_the_creation_key(self):
        template = self.env["product.template"].create(
            {"name": "Product without variants"}
        )
        self.assertNotIn("website_sale_variant_template_creation", template.env.context)

    def test_created_template_keeps_the_context_another_module_gave_it(self):
        # A module below this one may return the products it creates with a
        # context of its own. None of this module's dependencies does, so one
        # is invented here: the create this module's calls, with one key added
        classes = type(self.env["product.template"]).mro()
        below = next(
            model_class
            for model_class in classes[classes.index(ProductTemplate) + 1 :]
            if "create" in vars(model_class)
        )
        create_below = below.create

        def create_with_a_key_of_its_own(self, vals_list):
            return create_below(self, vals_list).with_context(another_module=True)

        with patch.object(below, "create", create_with_a_key_of_its_own):
            template = self.env["product.template"].create(
                {"name": "Product without variants"}
            )
        self.assertEqual(template.env.context.get("another_module"), True)
        self.assertNotIn("website_sale_variant_template_creation", template.env.context)

    def test_variant_made_later_for_a_published_template_is_unpublished(self):
        template = self.env["product.template"].create(
            {"name": "Product without variants", "is_published": True}
        )
        # Odoo allows one active variant without attributes: a second one is archived
        variant = self.env["product.product"].create(
            {"product_tmpl_id": template.id, "active": False}
        )
        self.assertFalse(variant.variant_is_published)
        self.assertTrue(template.is_published)

    def test_variant_made_later_with_its_product_from_the_context_is_unpublished(
        self,
    ):
        color = self.env["product.attribute"].create(
            {"name": "Color", "create_variant": "dynamic"}
        )
        red = self.env["product.attribute.value"].create(
            {"name": "Red", "attribute_id": color.id}
        )
        blue = self.env["product.attribute.value"].create(
            {"name": "Blue", "attribute_id": color.id}
        )
        template = self.env["product.template"].create(
            {
                "name": "Product with colors",
                "attribute_line_ids": [
                    (
                        0,
                        0,
                        {
                            "attribute_id": color.id,
                            "value_ids": [(6, 0, [red.id, blue.id])],
                        },
                    )
                ],
            }
        )
        line_values = template.attribute_line_ids.product_template_value_ids
        red_variant = template._create_product_variant(
            line_values.filtered(lambda x: x.product_attribute_value_id == red)
        )
        red_variant.variant_is_published = True
        # The values give no product: Odoo takes the one the context names
        blue_variant = (
            self.env["product.product"]
            .with_context(default_product_tmpl_id=template.id)
            .create(
                {
                    "product_template_attribute_value_ids": [
                        (
                            6,
                            0,
                            line_values.filtered(
                                lambda x: x.product_attribute_value_id == blue
                            ).ids,
                        )
                    ],
                    "is_published": True,
                }
            )
        )
        self.assertEqual(blue_variant.product_tmpl_id, template)
        self.assertFalse(blue_variant.variant_is_published)
        self.assertTrue(red_variant.variant_is_published)
        self.assertTrue(template.is_published)
