# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.exceptions import ValidationError

from .common import WooCommerceCase


class TestImportMapperSaleOrder(WooCommerceCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.eur = cls.env.ref("base.EUR")
        cls.usd = cls.env.ref("base.USD")
        (cls.eur | cls.usd).write({"active": True})

    def _bound_billing(self, pricelist=None):
        """A bound billing block whose customer has ``pricelist`` as its own;
        without one, the customer gets the pricelist Odoo falls back to
        (writing an empty pricelist would keep it in the cache instead)."""
        partner = self.env["res.partner"].create(
            {
                "name": "WooCommerce customer",
                "property_product_pricelist": pricelist.id,
            }
            if pricelist is not None
            else {"name": "WooCommerce customer"}
        )
        self.env["woocommerce.res.partner"].create(
            {
                "backend_id": self.backend.id,
                "odoo_id": partner.id,
                "woocommerce_address_type": "billing",
                "woocommerce_address_hash": "5001",
            }
        )
        return {"type": "billing", "hash": "5001"}

    def _order_values(self, for_create=True, billing=None, **record_values):
        record = {
            "id": 5001,
            "billing": billing
            if billing is not None
            else self._bound_billing(self.other_pricelist),
            "shipping": None,
            "payment_method": "",
            "currency": self.env.company.currency_id.name,
            "customer_note": "",
            "status": "processing",
            "line_items": [],
            **record_values,
        }
        with self.backend.work_on("woocommerce.sale.order") as work:
            mapper = work.component(usage="import.mapper")
            return mapper.map_record(record).values(for_create=for_create)

    def test_order_gets_the_discount_pricelist(self):
        self.assertEqual(
            self._order_values()["pricelist_id"], self.discount_pricelist.id
        )

    def test_order_keeps_the_discount_pricelist_over_the_partner_one(self):
        partner = self.env["res.partner"].create(
            {
                "name": "WooCommerce customer",
                "property_product_pricelist": self.other_pricelist.id,
            }
        )
        values = self._order_values()
        order = self.env["sale.order"].create(
            {"partner_id": partner.id, "pricelist_id": values["pricelist_id"]}
        )
        self.assertEqual(order.pricelist_id, self.discount_pricelist)

    def test_order_update_keeps_its_pricelist(self):
        self.assertNotIn("pricelist_id", self._order_values(for_create=False))

    def test_order_update_keeps_its_fiscal_position(self):
        values = self._order_values(
            for_create=False, billing=self._bound_billing(self.other_pricelist)
        )
        self.assertNotIn("fiscal_position_id", values)

    def test_order_update_keeps_its_salesperson_and_payment_terms(self):
        self.backend.salesperson_id = self.env.user
        self.backend.payment_term_id = self.env.ref(
            "account.account_payment_term_immediate"
        )
        values = self._order_values(for_create=False)
        self.assertNotIn("user_id", values)
        self.assertNotIn("payment_term_id", values)

    def test_order_without_discount_pricelist_gets_its_partner_pricelist(self):
        self.backend.discount_pricelist_id = False
        values = self._order_values(billing=self._bound_billing(self.other_pricelist))
        self.assertEqual(values["pricelist_id"], self.other_pricelist.id)

    def _archive_the_company_pricelists(self):
        """Archive every pricelist the company can use. The shop module keeps
        an active pricelist on every website, so the websites move to another
        company that has a pricelist of its own."""
        other_company = self.env["res.company"].create({"name": "Other company"})
        self.env["website"].search([]).write({"company_id": other_company.id})
        self.env["product.pricelist"].create(
            {
                "name": "Other company pricelist",
                "company_id": other_company.id,
                "website_id": False,
                "selectable": True,
            }
        )
        self.env["product.pricelist"].search(
            [("company_id", "in", [self.env.company.id, False])]
        ).write({"active": False})

    def test_order_without_active_pricelist_gets_the_company_default_one(self):
        self.backend.discount_pricelist_id = False
        self._archive_the_company_pricelists()
        self.env["ir.property"]._set_default(
            "property_product_pricelist",
            "res.partner",
            self.other_pricelist,
            self.env.company,
        )
        values = self._order_values(billing=self._bound_billing())
        self.assertEqual(values["pricelist_id"], self.other_pricelist.id)

    def test_order_without_any_pricelist_is_refused(self):
        # With no active pricelist, Odoo still gives the customer the
        # company's default one (the test above): only a company without
        # that default leaves it none
        self.backend.discount_pricelist_id = False
        self._archive_the_company_pricelists()
        self.env["ir.property"].search(
            [
                ("fields_id.model", "=", "res.partner"),
                ("fields_id.name", "=", "property_product_pricelist"),
                ("res_id", "=", False),
            ]
        ).unlink()
        self.env.company.name = "WooCommerce shop"
        with self.assertRaises(ValidationError) as error:
            self._order_values(billing=self._bound_billing())
        self.assertEqual(
            error.exception.args[0],
            "The WooCommerce order 5001 gets no pricelist: the backend has no "
            "discount pricelist, and the company 'WooCommerce shop' has neither an "
            "active pricelist nor a default one for its customer. Set a discount "
            "pricelist on the backend, or give the company an active pricelist.",
        )

    def test_order_in_another_currency_than_its_pricelist_is_refused(self):
        self.discount_pricelist.currency_id = self.usd
        with self.assertRaisesRegex(ValidationError, "but its pricelist"):
            self._order_values(currency="EUR")

    def test_order_in_another_currency_than_its_partner_pricelist_is_refused(self):
        self.backend.discount_pricelist_id = False
        self.other_pricelist.currency_id = self.usd
        with self.assertRaisesRegex(ValidationError, "but its pricelist"):
            self._order_values(
                currency="EUR", billing=self._bound_billing(self.other_pricelist)
            )
