# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl)

from unittest.mock import patch

from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import Form, SavepointCase

from ..hooks import post_init_hook
from ..models.product_template import ProductTemplate


class TestProductPublication(SavepointCase):
    # Each form that saves a product without variants fills its internal
    # reference: product_default_code_mandatory, which CI installs with every
    # module of the repository, makes it required on those forms

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))
        cls.size = cls.env["product.attribute"].create({"name": "Size"})
        cls.size_s = cls.env["product.attribute.value"].create(
            {"name": "S", "attribute_id": cls.size.id}
        )
        cls.size_m = cls.env["product.attribute.value"].create(
            {"name": "M", "attribute_id": cls.size.id}
        )
        cls.size_l = cls.env["product.attribute.value"].create(
            {"name": "L", "attribute_id": cls.size.id}
        )
        cls.size_xl = cls.env["product.attribute.value"].create(
            {"name": "XL", "attribute_id": cls.size.id}
        )

    def _create_template_with_sizes(self):
        return self.env["product.template"].create(
            {
                "name": "Product with sizes",
                "attribute_line_ids": [
                    (
                        0,
                        0,
                        {
                            "attribute_id": self.size.id,
                            "value_ids": [
                                (6, 0, [self.size_s.id, self.size_m.id, self.size_l.id])
                            ],
                        },
                    )
                ],
            }
        )

    # A product with variants

    def test_template_with_variants_shows_published_read_only(self):
        template = self._create_template_with_sizes()
        form = Form(template, view="product.product_template_only_form_view")
        self.assertFalse(form.is_published)
        with self.assertRaisesRegex(
            AssertionError, "can't write on readonly field is_published"
        ):
            form.is_published = True

    @staticmethod
    def _variant(template, value_name):
        return template.product_variant_ids.filtered(
            lambda v: v.product_template_attribute_value_ids.mapped("name")
            == [value_name]
        ).ensure_one()

    def test_publishing_a_variant_publishes_its_template(self):
        template = self._create_template_with_sizes()
        self.assertFalse(template.is_published)
        self._variant(template, "S").variant_is_published = True
        self.assertTrue(template.is_published)

    def test_publishing_a_variant_leaves_the_others_unpublished(self):
        template = self._create_template_with_sizes()
        self._variant(template, "S").variant_is_published = True
        self.assertFalse(self._variant(template, "M").variant_is_published)
        self.assertFalse(self._variant(template, "L").variant_is_published)

    def test_unpublishing_the_last_published_variant_unpublishes_its_template(self):
        template = self._create_template_with_sizes()
        variant_s = self._variant(template, "S")
        variant_s.variant_is_published = True
        self.assertTrue(template.is_published)
        variant_s.variant_is_published = False
        self.assertFalse(template.is_published)

    def test_archiving_a_published_variant_is_refused(self):
        template = self._create_template_with_sizes()
        variant_s = self._variant(template, "S")
        variant_s.variant_is_published = True
        with self.assertRaises(ValidationError) as error:
            variant_s.action_archive()
        self.assertEqual(
            error.exception.args[0],
            "Published products cannot be archived. Untick Published first on: "
            "Product with sizes (S)",
        )

    def test_archiving_an_unpublished_variant_of_a_published_template_passes(self):
        template = self._create_template_with_sizes()
        self._variant(template, "S").variant_is_published = True
        variant_m = self._variant(template, "M")
        variant_m.action_archive()
        self.assertFalse(variant_m.active)
        self.assertTrue(template.is_published)

    def test_variant_unpublished_and_archived_in_one_write_is_archived(self):
        template = self._create_template_with_sizes()
        variant_s = self._variant(template, "S")
        variant_s.variant_is_published = True
        self.assertTrue(template.is_published)
        variant_s.write({"active": False, "variant_is_published": False})
        self.assertFalse(variant_s.active)
        self.assertFalse(variant_s.variant_is_published)
        self.assertFalse(template.is_published)

    def test_archived_variant_refuses_publishing(self):
        template = self._create_template_with_sizes()
        variant_s = self._variant(template, "S")
        variant_s.action_archive()
        with self.assertRaises(ValidationError) as error:
            variant_s.variant_is_published = True
        self.assertEqual(
            error.exception.args[0],
            "Archived variants cannot be published. Unarchive first: "
            "Product with sizes (S)",
        )

    def test_archived_variant_that_kept_its_published_does_not_count(self):
        template = self._create_template_with_sizes()
        variant_s = self._variant(template, "S")
        variant_m = self._variant(template, "M")
        variant_s.action_archive()
        # A variant archived before version 14.0.0.1.2 can hold Published: that
        # state is written straight into the database
        variant_s.flush()
        self.env.cr.execute(
            "UPDATE product_product SET variant_is_published = true WHERE id = %s",
            (variant_s.id,),
        )
        variant_s.invalidate_cache(["variant_is_published"])
        variant_m.variant_is_published = True
        self.assertTrue(template.is_published)
        variant_m.variant_is_published = False
        self.assertTrue(variant_s.variant_is_published)
        self.assertFalse(template.is_published)

    def test_variant_that_kept_its_published_counts_once_unarchived(self):
        template = self._create_template_with_sizes()
        variant_s = self._variant(template, "S")
        variant_s.action_archive()
        # A variant archived before version 14.0.0.1.2 can hold Published: that
        # state is written straight into the database
        variant_s.flush()
        self.env.cr.execute(
            "UPDATE product_product SET variant_is_published = true WHERE id = %s",
            (variant_s.id,),
        )
        variant_s.invalidate_cache(["variant_is_published"])
        self.assertFalse(template.is_published)
        variant_s.action_unarchive()
        self.assertTrue(template.is_published)

    def test_variant_that_kept_its_published_is_not_unarchived_under_an_archived_template(
        self,
    ):
        template = self._create_template_with_sizes()
        variant_s = self._variant(template, "S")
        template.action_archive()
        # A variant archived before version 14.0.0.1.2 can hold Published: that
        # state is written straight into the database
        variant_s.flush()
        self.env.cr.execute(
            "UPDATE product_product SET variant_is_published = true WHERE id = %s",
            (variant_s.id,),
        )
        variant_s.invalidate_cache(["variant_is_published"])
        with self.assertRaises(ValidationError) as error:
            variant_s.write({"active": True})
        self.assertEqual(
            error.exception.args[0],
            "Archived products cannot be published. Unarchive first: "
            "Product with sizes",
        )

    def test_variant_archived_and_published_in_one_write_is_refused(self):
        template = self._create_template_with_sizes()
        variant_s = self._variant(template, "S")
        with self.assertRaises(ValidationError) as error:
            variant_s.write({"active": False, "variant_is_published": True})
        self.assertEqual(
            error.exception.args[0],
            "Published products cannot be archived. Untick Published first on: "
            "Product with sizes (S)",
        )

    def test_variant_restored_and_published_in_one_write_is_published(self):
        template = self._create_template_with_sizes()
        variant_s = self._variant(template, "S")
        variant_s.action_archive()
        variant_s.write({"active": True, "variant_is_published": True})
        self.assertTrue(variant_s.variant_is_published)
        self.assertTrue(template.is_published)

    def test_archiving_a_template_names_its_published_variants(self):
        template = self._create_template_with_sizes()
        self._variant(template, "S").variant_is_published = True
        self._variant(template, "M").variant_is_published = True
        with self.assertRaises(ValidationError) as error:
            template.action_archive()
        self.assertEqual(
            error.exception.args[0],
            "Published products cannot be archived. Untick Published first on: "
            "Product with sizes (S), Product with sizes (M)",
        )

    def test_removing_the_value_of_a_published_variant_odoo_archives_is_refused(self):
        template = self._create_template_with_sizes()
        variant_s = self._variant(template, "S")
        variant_s.variant_is_published = True
        # Odoo archives a variant it cannot delete, such as one in an order
        customer = self.env["res.partner"].create({"name": "Customer"})
        self.env["sale.order"].create(
            {
                "partner_id": customer.id,
                "order_line": [(0, 0, {"product_id": variant_s.id})],
            }
        )
        with self.assertRaises(ValidationError) as error:
            template.write(
                {
                    "attribute_line_ids": [
                        (
                            1,
                            template.attribute_line_ids.id,
                            {"value_ids": [(3, self.size_s.id)]},
                        )
                    ]
                }
            )
        self.assertEqual(
            error.exception.args[0],
            "Published products cannot be archived. Untick Published first on: "
            "Product with sizes (S)",
        )

    def test_adding_sizes_to_a_published_template_already_sold_is_refused(self):
        template = self.env["product.template"].create(
            {"name": "Product without variants", "is_published": True}
        )
        # Odoo archives a variant it cannot delete, such as one in an order
        customer = self.env["res.partner"].create({"name": "Customer"})
        self.env["sale.order"].create(
            {
                "partner_id": customer.id,
                "order_line": [(0, 0, {"product_id": template.product_variant_id.id})],
            }
        )
        with self.assertRaises(ValidationError) as error:
            template.write(
                {
                    "attribute_line_ids": [
                        (
                            0,
                            0,
                            {
                                "attribute_id": self.size.id,
                                "value_ids": [(6, 0, [self.size_s.id, self.size_m.id])],
                            },
                        )
                    ]
                }
            )
        self.assertEqual(
            error.exception.args[0],
            "Published products cannot be archived. Untick Published first on: "
            "Product without variants",
        )

    def test_archived_variant_of_an_archived_template_refuses_publishing(self):
        template = self._create_template_with_sizes()
        variant_s = self._variant(template, "S")
        template.action_archive()
        self.assertFalse(variant_s.active)
        with self.assertRaises(ValidationError) as error:
            variant_s.variant_is_published = True
        self.assertEqual(
            error.exception.args[0],
            "Archived products cannot be published. Unarchive first: "
            "Product with sizes",
        )

    def test_active_variant_of_an_archived_template_refuses_publishing(self):
        template = self._create_template_with_sizes()
        template.action_archive()
        # Odoo unarchives the variants of an archived product whose attributes
        # are edited, and leaves the product archived
        template.write(
            {
                "attribute_line_ids": [
                    (
                        1,
                        template.attribute_line_ids.id,
                        {"value_ids": [(4, self.size_xl.id)]},
                    )
                ]
            }
        )
        variant_s = self._variant(template, "S")
        self.assertTrue(variant_s.active)
        self.assertFalse(template.active)
        with self.assertRaises(ValidationError) as error:
            variant_s.variant_is_published = True
        self.assertEqual(
            error.exception.args[0],
            "Archived products cannot be published. Unarchive first: "
            "Product with sizes",
        )

    def test_variant_under_an_archived_template_written_active_and_published_is_refused(
        self,
    ):
        template = self._create_template_with_sizes()
        template.action_archive()
        # Odoo unarchives the variants of an archived product whose attributes
        # are edited, and leaves the product archived
        template.write(
            {
                "attribute_line_ids": [
                    (
                        1,
                        template.attribute_line_ids.id,
                        {"value_ids": [(4, self.size_xl.id)]},
                    )
                ]
            }
        )
        variant_s = self._variant(template, "S")
        self.assertTrue(variant_s.active)
        # Such a row of an import archives nothing: the product is what to unarchive
        with self.assertRaises(ValidationError) as error:
            variant_s.write({"active": True, "variant_is_published": True})
        self.assertEqual(
            error.exception.args[0],
            "Archived products cannot be published. Unarchive first: "
            "Product with sizes",
        )

    def test_variant_created_published_under_an_archived_template_is_refused(self):
        template = self.env["product.template"].create(
            {"name": "Product without variants"}
        )
        template.action_archive()
        with self.assertRaises(ValidationError) as error:
            self.env["product.product"].create(
                {"product_tmpl_id": template.id, "variant_is_published": True}
            )
        self.assertEqual(
            error.exception.args[0],
            "Archived products cannot be published. Unarchive first: "
            "Product without variants",
        )

    def test_published_variant_given_to_an_archived_template_is_refused(self):
        archived = self.env["product.template"].create({"name": "Archived product"})
        archived.action_archive()
        variant = (
            self.env["product.template"]
            .create({"name": "Published product", "is_published": True})
            .product_variant_id
        )
        with self.assertRaises(ValidationError) as error:
            variant.write({"product_tmpl_id": archived.id})
        self.assertEqual(
            error.exception.args[0],
            "Archived products cannot be published. Unarchive first: "
            "Archived product",
        )

    def test_published_variant_imported_into_an_archived_template_is_refused(self):
        archived = self.env["product.template"].create({"name": "Archived product"})
        archived.action_archive()
        variant = (
            self.env["product.template"]
            .create({"name": "Published product", "is_published": True})
            .product_variant_id
        )
        # An import finds an archived product by its external id, never by its
        # database id
        archived_id = archived.export_data(["id"])["datas"][0][0]
        variant_id = variant.export_data(["id"])["datas"][0][0]
        result = self.env["product.product"].load(
            ["id", "product_tmpl_id/id"], [[variant_id, archived_id]]
        )
        self.assertFalse(result["ids"])
        self.assertEqual(
            result["messages"][0]["message"],
            "Archived products cannot be published. Unarchive first: "
            "Archived product",
        )

    def test_template_with_variants_refuses_publishing_by_write(self):
        template = self._create_template_with_sizes()
        with self.assertRaises(UserError) as error:
            template.write({"is_published": True})
        self.assertEqual(
            error.exception.args[0],
            "The product 'Product with sizes' has variants, so it is published "
            "from them: tick Published on the variants you want to show and "
            "untick it on the others.",
        )

    def test_template_with_variants_refuses_unpublishing_by_write(self):
        template = self._create_template_with_sizes()
        self._variant(template, "S").variant_is_published = True
        with self.assertRaises(UserError) as error:
            template.write({"is_published": False})
        self.assertEqual(
            error.exception.args[0],
            "The product 'Product with sizes' has variants, so it is published "
            "from them: tick Published on the variants you want to show and "
            "untick it on the others.",
        )

    def test_template_with_a_one_value_attribute_refuses_publishing_by_write(self):
        template = self.env["product.template"].create(
            {
                "name": "Product with one size",
                "attribute_line_ids": [
                    (
                        0,
                        0,
                        {
                            "attribute_id": self.size.id,
                            "value_ids": [(6, 0, [self.size_s.id])],
                        },
                    )
                ],
            }
        )
        with self.assertRaises(UserError) as error:
            template.write({"is_published": True})
        self.assertEqual(
            error.exception.args[0],
            "The product 'Product with one size' has variants, so it is published "
            "from them: tick Published on the variants you want to show and "
            "untick it on the others.",
        )

    def test_template_with_variants_refuses_publishing_by_import(self):
        template = self._create_template_with_sizes()
        result = self.env["product.template"].load(
            [".id", "is_published"], [[str(template.id), "True"]]
        )
        self.assertFalse(result["ids"])
        self.assertEqual(
            result["messages"][0]["message"],
            "The product 'Product with sizes' has variants, so it is published "
            "from them: tick Published on the variants you want to show and "
            "untick it on the others.",
        )

    def test_template_with_variants_refuses_the_website_publish_button(self):
        template = self._create_template_with_sizes()
        with self.assertRaises(UserError) as error:
            template.website_publish_button()
        self.assertEqual(
            error.exception.args[0],
            "The product 'Product with sizes' has variants, so it is published "
            "from them: tick Published on the variants you want to show and "
            "untick it on the others.",
        )

    def test_template_created_with_variants_and_published_is_refused(self):
        with self.assertRaises(UserError) as error:
            self.env["product.template"].create(
                {
                    "name": "Product with sizes",
                    "is_published": True,
                    "attribute_line_ids": [
                        (
                            0,
                            0,
                            {
                                "attribute_id": self.size.id,
                                "value_ids": [(6, 0, [self.size_s.id, self.size_m.id])],
                            },
                        )
                    ],
                }
            )
        self.assertEqual(
            error.exception.args[0],
            "The product 'Product with sizes' has variants, so it is published "
            "from them: tick Published on the variants you want to show and "
            "untick it on the others.",
        )

    def test_template_with_variants_accepts_its_own_published_value(self):
        template = self._create_template_with_sizes()
        self._variant(template, "S").variant_is_published = True
        template.write({"is_published": True})
        self.assertFalse(self._variant(template, "M").variant_is_published)
        self.assertFalse(self._variant(template, "L").variant_is_published)

    def test_template_with_variants_accepts_an_import_of_its_own_published_value(
        self,
    ):
        template = self._create_template_with_sizes()
        self._variant(template, "S").variant_is_published = True
        result = self.env["product.template"].load(
            [".id", "is_published"], [[str(template.id), "True"]]
        )
        self.assertEqual(result["messages"], [])
        self.assertFalse(self._variant(template, "M").variant_is_published)
        self.assertFalse(self._variant(template, "L").variant_is_published)

    def test_template_with_variants_accepts_its_own_unpublished_value(self):
        template = self._create_template_with_sizes()
        template.write({"is_published": False})
        self.assertFalse(template.is_published)

    def test_template_with_variants_accepts_an_import_of_its_own_unpublished_value(
        self,
    ):
        template = self._create_template_with_sizes()
        result = self.env["product.template"].load(
            [".id", "is_published"], [[str(template.id), "False"]]
        )
        self.assertEqual(result["messages"], [])
        self.assertFalse(template.is_published)

    # A new variant

    def test_new_variant_of_a_published_template_is_unpublished(self):
        template = self._create_template_with_sizes()
        self._variant(template, "S").variant_is_published = True
        template.write(
            {
                "attribute_line_ids": [
                    (
                        1,
                        template.attribute_line_ids.id,
                        {"value_ids": [(4, self.size_xl.id)]},
                    )
                ]
            }
        )
        self.assertFalse(self._variant(template, "XL").variant_is_published)

    def test_new_variant_leaves_the_published_variants_published(self):
        template = self._create_template_with_sizes()
        self._variant(template, "S").variant_is_published = True
        template.write(
            {
                "attribute_line_ids": [
                    (
                        1,
                        template.attribute_line_ids.id,
                        {"value_ids": [(4, self.size_xl.id)]},
                    )
                ]
            }
        )
        self.assertTrue(self._variant(template, "S").variant_is_published)

    # A product without variants

    def test_publishing_a_template_without_variants_publishes_its_variant(self):
        template = self.env["product.template"].create(
            {"name": "Product without variants"}
        )
        self.assertFalse(template.product_variant_id.variant_is_published)
        form = Form(template, view="product.product_template_only_form_view")
        form.default_code = "REF"
        form.is_published = True
        form.save()
        self.assertTrue(template.product_variant_id.variant_is_published)

    def test_unpublishing_a_template_without_variants_unpublishes_its_variant(self):
        template = self.env["product.template"].create(
            {"name": "Product without variants"}
        )
        template.is_published = True
        self.assertTrue(template.product_variant_id.variant_is_published)
        form = Form(template, view="product.product_template_only_form_view")
        form.default_code = "REF"
        form.is_published = False
        form.save()
        self.assertFalse(template.product_variant_id.variant_is_published)

    def test_publishing_the_variant_of_a_template_without_variants_publishes_it(self):
        template = self.env["product.template"].create(
            {"name": "Product without variants"}
        )
        self.assertFalse(template.is_published)
        template.product_variant_id.variant_is_published = True
        self.assertTrue(template.is_published)

    def test_unpublishing_the_variant_of_a_template_without_variants_unpublishes_it(
        self,
    ):
        template = self.env["product.template"].create(
            {"name": "Product without variants"}
        )
        template.is_published = True
        self.assertTrue(template.is_published)
        template.product_variant_id.variant_is_published = False
        self.assertFalse(template.is_published)

    def test_archiving_a_published_template_without_variants_is_refused(self):
        template = self.env["product.template"].create(
            {"name": "Product without variants", "is_published": True}
        )
        with self.assertRaises(ValidationError) as error:
            template.action_archive()
        self.assertEqual(
            error.exception.args[0],
            "Published products cannot be archived. Untick Published first on: "
            "Product without variants",
        )

    def test_archived_template_without_variants_refuses_publishing(self):
        template = self.env["product.template"].create(
            {"name": "Product without variants"}
        )
        template.action_archive()
        with self.assertRaises(ValidationError) as error:
            template.write({"is_published": True})
        self.assertEqual(
            error.exception.args[0],
            "Archived products cannot be published. Unarchive first: "
            "Product without variants",
        )

    def test_template_without_variants_restored_and_published_at_once_is_refused(
        self,
    ):
        template = self.env["product.template"].create(
            {"name": "Product without variants"}
        )
        template.action_archive()
        # Odoo restores its variant only after the product's own write
        with self.assertRaises(ValidationError) as error:
            template.write({"active": True, "is_published": True})
        self.assertEqual(
            error.exception.args[0],
            "Archived variants cannot be published. Unarchive first: "
            "Product without variants",
        )

    def test_template_without_variants_archived_and_published_at_once_is_refused(
        self,
    ):
        template = self.env["product.template"].create(
            {"name": "Product without variants"}
        )
        with self.assertRaises(ValidationError) as error:
            template.write({"active": False, "is_published": True})
        self.assertEqual(
            error.exception.args[0],
            "Archived products cannot be published. Unarchive first: "
            "Product without variants",
        )

    def test_template_without_variants_unpublished_and_archived_at_once_is_archived(
        self,
    ):
        template = self.env["product.template"].create(
            {"name": "Product without variants", "is_published": True}
        )
        variant = template.product_variant_id
        self.assertTrue(variant.variant_is_published)
        template.write({"active": False, "is_published": False})
        self.assertFalse(template.active)
        self.assertFalse(template.is_published)
        self.assertFalse(variant.active)
        self.assertFalse(variant.variant_is_published)

    def test_archived_template_without_variants_accepts_an_import_of_its_own_value(
        self,
    ):
        template = self.env["product.template"].create(
            {"name": "Product without variants"}
        )
        template.action_archive()
        external_id, exported_box = template.export_data(["id", "is_published"])[
            "datas"
        ][0]
        self.assertEqual(exported_box, False)
        result = self.env["product.template"].load(
            ["id", "is_published"], [[external_id, "False"]]
        )
        self.assertEqual(result["messages"], [])
        self.assertFalse(template.is_published)

    def test_template_created_archived_and_published_is_refused(self):
        with self.assertRaises(ValidationError) as error:
            self.env["product.template"].create(
                {
                    "name": "Product without variants",
                    "active": False,
                    "is_published": True,
                }
            )
        self.assertEqual(
            error.exception.args[0],
            "Published products cannot be archived. Untick Published first on: "
            "Product without variants",
        )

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

    def test_adding_variants_makes_the_published_box_read_only(self):
        template = self.env["product.template"].create(
            {"name": "Product without variants"}
        )
        template.is_published = True
        template.write(
            {
                "attribute_line_ids": [
                    (
                        0,
                        0,
                        {
                            "attribute_id": self.size.id,
                            "value_ids": [(6, 0, [self.size_s.id, self.size_m.id])],
                        },
                    )
                ]
            }
        )
        form = Form(template, view="product.product_template_only_form_view")
        with self.assertRaisesRegex(
            AssertionError, "can't write on readonly field is_published"
        ):
            form.is_published = False

    def test_adding_variants_to_a_published_template_gives_unpublished_variants(
        self,
    ):
        template = self.env["product.template"].create(
            {"name": "Product without variants"}
        )
        template.is_published = True
        template.write(
            {
                "attribute_line_ids": [
                    (
                        0,
                        0,
                        {
                            "attribute_id": self.size.id,
                            "value_ids": [(6, 0, [self.size_s.id, self.size_m.id])],
                        },
                    )
                ]
            }
        )
        self.assertFalse(self._variant(template, "S").variant_is_published)
        self.assertFalse(self._variant(template, "M").variant_is_published)

    def test_adding_variants_to_a_published_template_unpublishes_it(self):
        template = self.env["product.template"].create(
            {"name": "Product without variants"}
        )
        template.is_published = True
        self.assertTrue(template.is_published)
        template.write(
            {
                "attribute_line_ids": [
                    (
                        0,
                        0,
                        {
                            "attribute_id": self.size.id,
                            "value_ids": [(6, 0, [self.size_s.id, self.size_m.id])],
                        },
                    )
                ]
            }
        )
        self.assertFalse(template.is_published)

    def test_removing_every_attribute_from_a_published_template_unpublishes_it(self):
        template = self._create_template_with_sizes()
        self._variant(template, "S").variant_is_published = True
        self.assertTrue(template.is_published)
        template.write({"attribute_line_ids": [(2, template.attribute_line_ids.id)]})
        variant = template.product_variant_ids.ensure_one()
        self.assertFalse(variant.variant_is_published)
        self.assertFalse(template.is_published)

    def test_publishing_a_template_leaves_its_archived_variants_unpublished(self):
        template = self._create_template_with_sizes()
        variant_s = self._variant(template, "S")
        # Odoo archives a variant it cannot delete, such as one in an order
        customer = self.env["res.partner"].create({"name": "Customer"})
        self.env["sale.order"].create(
            {
                "partner_id": customer.id,
                "order_line": [(0, 0, {"product_id": variant_s.id})],
            }
        )
        template.write({"attribute_line_ids": [(2, template.attribute_line_ids.id)]})
        self.assertFalse(variant_s.active)
        template.is_published = True
        self.assertFalse(variant_s.variant_is_published)

    def test_publishing_a_template_without_the_active_test_leaves_an_archived_variant(
        self,
    ):
        template = self.env["product.template"].create(
            {"name": "Product without variants"}
        )
        # Odoo allows one active variant without attributes: a second one is archived
        archived_variant = self.env["product.product"].create(
            {"product_tmpl_id": template.id, "active": False}
        )
        # Code that also handles archived records writes without the active test
        template.with_context(active_test=False).is_published = True
        self.assertTrue(template.product_variant_id.variant_is_published)
        self.assertFalse(archived_variant.variant_is_published)

    # The product's box under its two names

    def test_template_written_with_the_two_names_of_its_box_apart_is_refused(self):
        template = self.env["product.template"].create(
            {"name": "Product without variants"}
        )
        with self.assertRaises(UserError) as error:
            template.write({"is_published": True, "website_published": False})
        self.assertEqual(
            error.exception.args[0],
            "Product published and Visible on current website are the same box, "
            "and here they have different values. Give only one of them, or the "
            "same value to both.",
        )

    def test_template_written_with_the_two_names_of_its_box_alike_is_published(self):
        template = self.env["product.template"].create(
            {"name": "Product without variants"}
        )
        template.write({"is_published": True, "website_published": True})
        self.assertTrue(template.is_published)
        self.assertTrue(template.product_variant_id.variant_is_published)

    def test_template_created_with_the_two_names_of_its_box_apart_is_refused(self):
        with self.assertRaises(UserError) as error:
            self.env["product.template"].create(
                {
                    "name": "Product without variants",
                    "is_published": False,
                    "website_published": True,
                }
            )
        self.assertEqual(
            error.exception.args[0],
            "Product published and Visible on current website are the same box, "
            "and here they have different values. Give only one of them, or the "
            "same value to both.",
        )

    def test_template_imported_with_the_two_names_of_its_box_apart_is_refused(self):
        template = self.env["product.template"].create(
            {"name": "Product without variants"}
        )
        external_id = template.export_data(["id"])["datas"][0][0]
        result = self.env["product.template"].load(
            ["id", "is_published", "website_published"],
            [[external_id, "True", "False"]],
        )
        self.assertFalse(result["ids"])
        self.assertEqual(
            result["messages"][0]["message"],
            "Product published and Visible on current website are the same box, "
            "and here they have different values. Give only one of them, or the "
            "same value to both.",
        )

    def test_template_created_with_the_two_names_apart_in_its_nested_variant_is_refused(
        self,
    ):
        with self.assertRaises(UserError) as error:
            self.env["product.template"].create(
                {
                    "name": "Product without variants",
                    "product_variant_ids": [
                        (0, 0, {"is_published": True, "website_published": False})
                    ],
                }
            )
        self.assertEqual(
            error.exception.args[0],
            "Product published and Visible on current website are the same box, "
            "and here they have different values. Give only one of them, or the "
            "same value to both.",
        )

    def test_variant_written_with_the_two_names_of_its_product_s_box_apart_is_refused(
        self,
    ):
        variant = (
            self.env["product.template"]
            .create({"name": "Product without variants"})
            .product_variant_id
        )
        with self.assertRaises(UserError) as error:
            variant.write({"is_published": False, "website_published": True})
        self.assertEqual(
            error.exception.args[0],
            "Product published and Visible on current website are the same box, "
            "and here they have different values. Give only one of them, or the "
            "same value to both.",
        )

    def test_product_created_from_its_variant_with_the_two_names_apart_is_refused(
        self,
    ):
        with self.assertRaises(UserError) as error:
            self.env["product.product"].create(
                {
                    "name": "Product without variants",
                    "is_published": True,
                    "website_published": False,
                }
            )
        self.assertEqual(
            error.exception.args[0],
            "Product published and Visible on current website are the same box, "
            "and here they have different values. Give only one of them, or the "
            "same value to both.",
        )

    # Duplication

    def test_copy_of_a_template_with_published_variants_has_unpublished_variants(
        self,
    ):
        template = self._create_template_with_sizes()
        self._variant(template, "S").variant_is_published = True
        self._variant(template, "M").variant_is_published = True
        copy = template.copy()
        # How many variants the copy has depends on the modules installed:
        # product_template_duplicate_no_attributes copies no attribute
        self.assertTrue(copy.product_variant_ids)
        self.assertFalse(copy.product_variant_ids.filtered("variant_is_published"))

    # Installation

    def test_install_publishes_the_active_variants_of_a_published_template(self):
        template = self._create_template_with_sizes()
        self._variant(template, "S").variant_is_published = True
        variant_m = self._variant(template, "M")
        variant_l = self._variant(template, "L")
        post_init_hook(self.env.cr, self.registry)
        self.assertTrue(variant_m.variant_is_published)
        self.assertTrue(variant_l.variant_is_published)

    def test_install_leaves_an_archived_variant_of_a_published_template_unpublished(
        self,
    ):
        template = self._create_template_with_sizes()
        self._variant(template, "S").variant_is_published = True
        variant_l = self._variant(template, "L")
        variant_l.action_archive()
        post_init_hook(self.env.cr, self.registry)
        self.assertFalse(variant_l.variant_is_published)

    def test_install_leaves_the_variants_of_an_unpublished_template_unpublished(self):
        template = self._create_template_with_sizes()
        post_init_hook(self.env.cr, self.registry)
        self.assertFalse(self._variant(template, "S").variant_is_published)
        self.assertFalse(self._variant(template, "M").variant_is_published)
        self.assertFalse(self._variant(template, "L").variant_is_published)

    def test_install_unpublishes_an_archived_published_template(self):
        template = self.env["product.template"].create(
            {"name": "Product without variants"}
        )
        variant = template.product_variant_id
        template.action_archive()
        # Before the install the website keeps Published on an archived
        # product: that state is written straight into the database
        template.flush()
        self.env.cr.execute(
            "UPDATE product_template SET is_published = true WHERE id = %s",
            (template.id,),
        )
        template.invalidate_cache(["is_published"])
        post_init_hook(self.env.cr, self.registry)
        self.assertFalse(template.is_published)
        self.assertFalse(variant.variant_is_published)

    def test_install_leaves_an_active_variant_of_an_archived_template_unpublished(
        self,
    ):
        template = self._create_template_with_sizes()
        template.action_archive()
        # Odoo unarchives the variants of an archived product whose attributes
        # are edited, and leaves the product archived
        template.write(
            {
                "attribute_line_ids": [
                    (
                        1,
                        template.attribute_line_ids.id,
                        {"value_ids": [(4, self.size_xl.id)]},
                    )
                ]
            }
        )
        variant_s = self._variant(template, "S")
        self.assertTrue(variant_s.active)
        # Before the install the website keeps Published on an archived
        # product: that state is written straight into the database
        template.flush()
        self.env.cr.execute(
            "UPDATE product_template SET is_published = true WHERE id = %s",
            (template.id,),
        )
        template.invalidate_cache(["is_published"])
        post_init_hook(self.env.cr, self.registry)
        self.assertFalse(variant_s.variant_is_published)
        self.assertFalse(template.is_published)

    def test_install_unpublishes_a_template_whose_only_variant_is_archived(self):
        template = self.env["product.template"].create(
            {"name": "Product without variants"}
        )
        variant = template.product_variant_id
        # A write archives the variant alone and leaves its product active
        variant.write({"active": False})
        # Before the install the website keeps Published on such a product:
        # that state is written straight into the database
        template.flush()
        self.env.cr.execute(
            "UPDATE product_template SET is_published = true WHERE id = %s",
            (template.id,),
        )
        template.invalidate_cache(["is_published"])
        post_init_hook(self.env.cr, self.registry)
        self.assertTrue(template.active)
        self.assertFalse(template.is_published)
        self.assertFalse(variant.variant_is_published)

    def _create_template_with_colors_made_on_demand(self):
        # Odoo creates no variant for it until an order or the website's own
        # pages ask for one
        color = self.env["product.attribute"].create(
            {"name": "Color", "create_variant": "dynamic"}
        )
        red = self.env["product.attribute.value"].create(
            {"name": "Red", "attribute_id": color.id}
        )
        return self.env["product.template"].create(
            {
                "name": "Product with colors",
                "attribute_line_ids": [
                    (0, 0, {"attribute_id": color.id, "value_ids": [(6, 0, red.ids)]})
                ],
            }
        )

    def test_install_keeps_published_a_template_with_no_variant_yet(self):
        template = self._create_template_with_colors_made_on_demand()
        self.assertFalse(template.with_context(active_test=False).product_variant_ids)
        # Before the install the website keeps Published on such a product:
        # that state is written straight into the database
        template.flush()
        self.env.cr.execute(
            "UPDATE product_template SET is_published = true WHERE id = %s",
            (template.id,),
        )
        template.invalidate_cache(["is_published"])
        post_init_hook(self.env.cr, self.registry)
        self.assertTrue(template.is_published)

    def test_install_unpublishes_an_archived_template_with_no_variant_yet(self):
        template = self._create_template_with_colors_made_on_demand()
        template.action_archive()
        self.assertFalse(template.with_context(active_test=False).product_variant_ids)
        # Before the install the website keeps Published on an archived
        # product: that state is written straight into the database
        template.flush()
        self.env.cr.execute(
            "UPDATE product_template SET is_published = true WHERE id = %s",
            (template.id,),
        )
        template.invalidate_cache(["is_published"])
        post_init_hook(self.env.cr, self.registry)
        self.assertFalse(template.is_published)

    # A product with no variant at all

    def test_published_template_with_no_variant_yet_cannot_be_archived(self):
        template = self._create_template_with_colors_made_on_demand()
        # The install keeps Published on such a product: that state is written
        # straight into the database
        template.flush()
        self.env.cr.execute(
            "UPDATE product_template SET is_published = true WHERE id = %s",
            (template.id,),
        )
        template.invalidate_cache(["is_published"])
        with self.assertRaises(ValidationError) as error:
            template.action_archive()
        self.assertEqual(
            error.exception.args[0],
            "Published products cannot be archived. Untick Published first on: "
            "Product with colors",
        )

    def test_published_template_with_no_variant_yet_is_archived_once_unpublished(
        self,
    ):
        template = self._create_template_with_colors_made_on_demand()
        # The install keeps Published on such a product: that state is written
        # straight into the database
        template.flush()
        self.env.cr.execute(
            "UPDATE product_template SET is_published = true WHERE id = %s",
            (template.id,),
        )
        template.invalidate_cache(["is_published"])
        template.is_published = False
        template.action_archive()
        self.assertFalse(template.active)
        self.assertFalse(template.is_published)

    def test_archived_template_left_with_no_variant_refuses_publishing(self):
        template = self.env["product.template"].create(
            {"name": "Product without variants"}
        )
        other_template = self.env["product.template"].create({"name": "Other product"})
        variant = template.product_variant_id
        template.action_archive()
        # Code or an import can give a product's only variant to another one
        variant.product_tmpl_id = other_template
        self.assertFalse(template.with_context(active_test=False).product_variant_ids)
        with self.assertRaises(ValidationError) as error:
            template.is_published = True
        self.assertEqual(
            error.exception.args[0],
            "Archived products cannot be published. Unarchive first: "
            "Product without variants",
        )

    def test_published_template_with_no_variant_yet_takes_an_import_of_its_row(self):
        template = self._create_template_with_colors_made_on_demand()
        # The install keeps Published on such a product: that state is written
        # straight into the database
        template.flush()
        self.env.cr.execute(
            "UPDATE product_template SET is_published = true WHERE id = %s",
            (template.id,),
        )
        template.invalidate_cache(["is_published"])
        # An exported row gives the product's archiving, unchanged
        result = self.env["product.template"].load(
            [".id", "active"], [[str(template.id), "True"]]
        )
        self.assertEqual(result["messages"], [])
        self.assertTrue(template.active)
        self.assertTrue(template.is_published)
