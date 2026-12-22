# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.exceptions import UserError

from .common import WooCommerceCase


class TestProductPublication(WooCommerceCase):
    """A product with variants is published from its variants, with the
    connector installed too, and the shop receives the status of each one."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang="en_US"))

    # A product with variants

    def test_template_with_variants_refuses_publishing_by_write(self):
        template = self._create_variable_template()
        with self.assertRaises(UserError) as error:
            template.write({"is_published": True})
        self.assertEqual(
            error.exception.args[0],
            "The product 'Variable product' has variants, so it is published "
            "from them: tick Published on the variants you want to show and "
            "untick it on the others.",
        )

    def test_template_with_variants_refuses_unpublishing_by_write(self):
        template = self._create_variable_template()
        self._variant(template, "Small").variant_is_published = True
        with self.assertRaises(UserError) as error:
            template.write({"is_published": False})
        self.assertEqual(
            error.exception.args[0],
            "The product 'Variable product' has variants, so it is published "
            "from them: tick Published on the variants you want to show and "
            "untick it on the others.",
        )

    def test_template_with_variants_refuses_publishing_by_import(self):
        template = self._create_variable_template()
        result = self.env["product.template"].load(
            [".id", "is_published"], [[str(template.id), "True"]]
        )
        self.assertFalse(result["ids"])
        self.assertEqual(
            result["messages"][0]["message"],
            "The product 'Variable product' has variants, so it is published "
            "from them: tick Published on the variants you want to show and "
            "untick it on the others.",
        )

    def test_template_with_variants_accepts_its_own_published_value(self):
        template = self._create_variable_template()
        self._variant(template, "Small").variant_is_published = True
        template.write({"is_published": True})
        self.assertFalse(self._variant(template, "Large").variant_is_published)

    def test_variant_archived_with_its_box_by_an_older_version_never_counts(self):
        template = self._create_variable_template()
        small = self._variant(template, "Small")
        small.action_archive()
        # A variant archived by an older version of website_sale_variant can
        # hold Published: that state is written straight into the database
        self.env.flush_all()
        self.env.cr.execute(
            "UPDATE product_product SET variant_is_published = true WHERE id = %s",
            (small.id,),
        )
        small.invalidate_recordset(["variant_is_published"])
        # Code that handles archived records too computes the box without the
        # active test
        self.env.add_to_compute(template._fields["is_published"], template)
        template.with_context(active_test=False)._recompute_recordset(["is_published"])
        self.assertFalse(template.is_published)

    # What the shop receives

    def test_template_with_a_published_variant_is_sent_published(self):
        template = self._create_variable_template()
        self._variant(template, "Small").variant_is_published = True
        values = self._mapped_values("woocommerce.product.template", template)
        self.assertEqual(values["status"], "publish")

    def test_template_without_published_variants_is_sent_private(self):
        template = self._create_variable_template()
        values = self._mapped_values("woocommerce.product.template", template)
        self.assertEqual(values["status"], "private")

    def test_published_variant_is_sent_published(self):
        template = self._create_variable_template()
        small = self._variant(template, "Small")
        small.default_code = "WC-STATUS"
        small.variant_is_published = True
        values = self._mapped_values("woocommerce.product.product", small)
        self.assertEqual(values["status"], "publish")

    def test_unpublished_variant_of_a_published_template_is_sent_private(self):
        template = self._create_variable_template()
        small = self._variant(template, "Small")
        small.default_code = "WC-STATUS"
        self._variant(template, "Large").variant_is_published = True
        values = self._mapped_values("woocommerce.product.product", small)
        self.assertEqual(values["status"], "private")

    def test_published_template_without_variants_is_sent_published(self):
        template = self._create_template("WooCommerce simple product")
        template.write({"default_code": "WC-STATUS", "taxes_id": [(5, 0, 0)]})
        template.is_published = True
        values = self._mapped_values("woocommerce.product.template", template)
        self.assertEqual(values["status"], "publish")

    def test_unpublished_template_without_variants_is_sent_private(self):
        template = self._create_template("WooCommerce simple product")
        template.write({"default_code": "WC-STATUS", "taxes_id": [(5, 0, 0)]})
        values = self._mapped_values("woocommerce.product.template", template)
        self.assertEqual(values["status"], "private")
