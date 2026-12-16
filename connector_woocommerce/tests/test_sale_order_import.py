# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from unittest.mock import patch

from odoo_test_helper import FakeModelLoader
from psycopg2 import OperationalError, errorcodes

from odoo.exceptions import ValidationError

from .common import (
    WooCommerceSaleOrderConcurrentImportCase,
    WooCommerceSaleOrderImportCase,
)


class TestSaleOrderImport(WooCommerceSaleOrderImportCase):
    def test_new_buyer_gets_a_customer_with_its_two_addresses(self):
        self.backend.salesperson_id = self.salesperson
        self.backend.payment_term_id = self.immediate_payment
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce",
                "buyer",
                address_1="Carrer de Mallorca 1",
                city="Barcelona",
                state="B",
                postcode="08001",
                country="ES",
                email="buyer@example.com",
                phone="600000001",
            ),
            shipping=self._address_block(
                "WooCommerce",
                "buyer",
                address_1="Carrer de Provença 2",
                city="Girona",
                state="GI",
                postcode="17001",
                phone="600000002",
            ),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        customer = sale.partner_id
        self.assertEqual(customer.name, "WooCommerce buyer")
        self.assertFalse(customer.parent_id)
        self.assertEqual(customer.type, "contact")
        self.assertEqual(customer.company_type, "company")
        self.assertEqual(customer.street, "Carrer de Mallorca 1")
        self.assertEqual(customer.city, "Barcelona")
        self.assertEqual(customer.zip, "08001")
        self.assertEqual(customer.state_id, self.env.ref("base.state_es_b"))
        self.assertEqual(customer.country_id, self.env.ref("base.es"))
        self.assertEqual(customer.phone, "600000001")
        self.assertFalse(customer.mobile)
        self.assertEqual(customer.email, "buyer@example.com")
        self.assertEqual(customer.property_product_pricelist, self.discount_pricelist)
        self.assertEqual(customer.customer_payment_mode_id, self.card)
        self.assertEqual(customer.user_id, self.salesperson)
        self.assertEqual(customer.property_payment_term_id, self.immediate_payment)
        invoice_address = sale.partner_invoice_id
        self.assertEqual(invoice_address.parent_id, customer)
        self.assertEqual(invoice_address.type, "invoice")
        self.assertEqual(invoice_address.company_type, "person")
        self.assertEqual(invoice_address.name, "WooCommerce buyer")
        self.assertEqual(invoice_address.email, "buyer@example.com")
        self.assertEqual(invoice_address.phone, "600000001")
        self.assertFalse(invoice_address.mobile)
        delivery_address = sale.partner_shipping_id
        self.assertEqual(delivery_address.parent_id, customer)
        self.assertEqual(delivery_address.type, "delivery")
        self.assertEqual(delivery_address.street, "Carrer de Provença 2")
        self.assertEqual(delivery_address.phone, "600000002")
        self.assertFalse(delivery_address.mobile)
        self.assertEqual(customer.child_ids, invoice_address | delivery_address)
        self.assertEqual(sale.payment_mode_id, self.card)
        self.assertEqual(sale.pricelist_id, self.discount_pricelist)
        self.assertEqual(sale.user_id, self.salesperson)
        self.assertEqual(sale.payment_term_id, self.immediate_payment)
        self.assertEqual(sale.client_order_ref, "WC-30001")
        self.assertEqual(sale.state, "sale")

    def test_new_buyer_gets_the_automatic_fiscal_position_of_its_country(self):
        # The only automatic fiscal position is the test's
        self.env["account.fiscal.position"].search([("auto_apply", "=", True)]).write(
            {"auto_apply": False}
        )
        in_spain = self.env["account.fiscal.position"].create(
            {
                "name": "WooCommerce Spain",
                "auto_apply": True,
                "country_id": self.env.ref("base.es").id,
            }
        )
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        self.assertEqual(sale.partner_id.property_account_position_id, in_spain)
        self.assertEqual(sale.fiscal_position_id, in_spain)

    def test_new_buyer_where_no_fiscal_position_applies_gets_none(self):
        # The only automatic fiscal position is France's
        self.env["account.fiscal.position"].search([("auto_apply", "=", True)]).write(
            {"auto_apply": False}
        )
        self.env["account.fiscal.position"].create(
            {
                "name": "WooCommerce France",
                "auto_apply": True,
                "country_id": self.env.ref("base.fr").id,
            }
        )
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        self.assertFalse(sale.partner_id.property_account_position_id)
        self.assertFalse(sale.fiscal_position_id)

    def test_buyer_without_vat_billed_elsewhere_gets_its_delivery_country_s_position(
        self,
    ):
        # Odoo reads the delivery address unless the company and the customer
        # have VAT numbers of one EU country: a company with a Spanish one, as
        # in production, and a buyer with none (this suite's orders carry no
        # NIF); the NIF module's tests cover a buyer with a Spanish one
        self.env.company.vat = "ESB12345674"
        # The only automatic fiscal position is the test's, for Spain
        self.env["account.fiscal.position"].search([("auto_apply", "=", True)]).write(
            {"auto_apply": False}
        )
        in_spain = self.env["account.fiscal.position"].create(
            {
                "name": "WooCommerce Spain",
                "auto_apply": True,
                "country_id": self.env.ref("base.es").id,
            }
        )
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce",
                "buyer",
                email="buyer@example.com",
                address_1="Avinguda Meritxell 1",
                city="Andorra la Vella",
                state="",
                postcode="AD500",
                country="AD",
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        self.assertEqual(sale.fiscal_position_id, in_spain)
        self.assertEqual(sale.partner_id.property_account_position_id, in_spain)

    def test_customer_fiscal_position_wins_on_its_order(self):
        own = self.env["account.fiscal.position"].create({"name": "WooCommerce own"})
        self.env["account.fiscal.position"].create(
            {
                "name": "WooCommerce Spain",
                "auto_apply": True,
                "country_id": self.env.ref("base.es").id,
            }
        )
        customer = self.env["res.partner"].create(
            {
                "name": "WooCommerce buyer",
                "property_account_position_id": own.id,
                "child_ids": [(0, 0, {"name": "WooCommerce contact person"})],
            }
        )
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        self.assertEqual(sale.fiscal_position_id, own)
        self.assertEqual(customer.property_account_position_id, own)

    def test_order_of_a_customer_without_one_gets_its_delivery_fiscal_position(
        self,
    ):
        # The only automatic fiscal positions are the test's
        self.env["account.fiscal.position"].search([("auto_apply", "=", True)]).write(
            {"auto_apply": False}
        )
        self.env["account.fiscal.position"].create(
            {
                "name": "WooCommerce Spain",
                "auto_apply": True,
                "country_id": self.env.ref("base.es").id,
            }
        )
        in_france = self.env["account.fiscal.position"].create(
            {
                "name": "WooCommerce France",
                "auto_apply": True,
                "country_id": self.env.ref("base.fr").id,
            }
        )
        customer = self.env["res.partner"].create(
            {
                "name": "WooCommerce buyer",
                "child_ids": [(0, 0, {"name": "WooCommerce contact person"})],
            }
        )
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block(
                "WooCommerce",
                "buyer",
                address_1="Rue de Rivoli 1",
                city="Paris",
                state="",
                postcode="75001",
                country="FR",
            ),
        )
        self._import_order(order)
        self.assertEqual(self._imported_order(order).fiscal_position_id, in_france)
        # A customer the import finds keeps its own fiscal position, none here
        self.assertFalse(customer.property_account_position_id)

    def test_order_without_delivery_address_gets_its_invoice_address_s_position(
        self,
    ):
        # The only automatic fiscal positions are the test's
        self.env["account.fiscal.position"].search([("auto_apply", "=", True)]).write(
            {"auto_apply": False}
        )
        in_spain = self.env["account.fiscal.position"].create(
            {
                "name": "WooCommerce Spain",
                "auto_apply": True,
                "country_id": self.env.ref("base.es").id,
            }
        )
        self.env["account.fiscal.position"].create(
            {
                "name": "WooCommerce France",
                "auto_apply": True,
                "country_id": self.env.ref("base.fr").id,
            }
        )
        self.env["res.partner"].create(
            {
                "name": "WooCommerce buyer",
                "street": "Rue de Rivoli 1",
                "city": "Paris",
                "zip": "75001",
                "country_id": self.env.ref("base.fr").id,
                "child_ids": [(0, 0, {"name": "WooCommerce contact person"})],
            }
        )
        # What the shop sends for an order without a delivery address
        no_delivery_address = {
            "first_name": "",
            "last_name": "",
            "company": "",
            "address_1": "",
            "address_2": "",
            "city": "",
            "state": "",
            "postcode": "",
            "country": "",
            "phone": "",
        }
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=no_delivery_address,
        )
        self._import_order(order)
        self.assertEqual(self._imported_order(order).fiscal_position_id, in_spain)

    def test_backend_without_salesperson_and_payment_terms_leaves_odoo_s(self):
        thirty_days = self.env.ref("account.account_payment_term_30days")
        self.env["ir.property"]._set_default(
            "property_payment_term_id", "res.partner", thirty_days, self.env.company
        )
        # Defaults a user set: an empty backend value must not clear them
        self.env["ir.default"].set("sale.order", "payment_term_id", thirty_days.id)
        self.env["ir.default"].set("res.partner", "user_id", self.salesperson.id)
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        self.assertEqual(sale.user_id, self.env.user)
        self.assertEqual(sale.payment_term_id, thirty_days)
        self.assertEqual(sale.partner_id.user_id, self.salesperson)
        self.assertEqual(sale.partner_id.property_payment_term_id, thirty_days)

    def test_backend_s_salesperson_brings_its_sales_team(self):
        job_user_team = self.env["crm.team"].create(
            {"name": "Job user's team", "sequence": 1000}
        )
        salesperson_team = self.env["crm.team"].create(
            {"name": "WooCommerce salesperson's team", "sequence": 1000}
        )
        self.env.user.sale_team_id = job_user_team
        self.salesperson.sale_team_id = salesperson_team
        self.backend.salesperson_id = self.salesperson
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        self.assertEqual(sale.user_id, self.salesperson)
        self.assertEqual(sale.team_id, salesperson_team)

    def test_backend_s_salesperson_without_a_team_leaves_the_order_s_team(self):
        job_user_team = self.env["crm.team"].create(
            {"name": "Job user's team", "sequence": 1000}
        )
        self.env.user.sale_team_id = job_user_team
        # Odoo's last resort, the first sales team, is another team
        self.assertNotEqual(self.env["crm.team"].search([], limit=1), job_user_team)
        self.backend.salesperson_id = self.salesperson
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        self.assertEqual(sale.user_id, self.salesperson)
        self.assertEqual(sale.team_id, job_user_team)

    def test_backend_s_salesperson_without_a_team_leaves_the_order_s_default_team(
        self,
    ):
        self.env.user.sale_team_id = self.env["crm.team"].create(
            {"name": "Job user's team", "sequence": 1000}
        )
        # This database gives every new order a team of its own choosing
        web_team = self.env["crm.team"].create({"name": "Web team", "sequence": 1001})
        self.env["ir.default"].set("sale.order", "team_id", web_team.id)
        self.backend.salesperson_id = self.salesperson
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        self.assertEqual(sale.user_id, self.salesperson)
        self.assertEqual(sale.team_id, web_team)

    def test_buyer_without_another_delivery_address_gets_both_addresses(self):
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        self.assertEqual(sale.partner_invoice_id.type, "invoice")
        self.assertEqual(sale.partner_shipping_id.type, "delivery")
        self.assertEqual(
            sale.partner_id.child_ids,
            sale.partner_invoice_id | sale.partner_shipping_id,
        )

    def test_same_blocks_again_reuse_their_contacts(self):
        billing = self._address_block("WooCommerce", "buyer", email="buyer@example.com")
        shipping = self._address_block("WooCommerce", "buyer")
        first_order = self._shop_order(30001, billing, shipping)
        second_order = self._shop_order(30002, billing, shipping)
        self._import_order(first_order)
        contacts = self._all_contacts()
        self._import_order(second_order)
        self.assertEqual(self._all_contacts(), contacts)
        first_sale = self._imported_order(first_order)
        second_sale = self._imported_order(second_order)
        self.assertEqual(second_sale.partner_id, first_sale.partner_id)
        self.assertEqual(second_sale.partner_invoice_id, first_sale.partner_invoice_id)
        self.assertEqual(
            second_sale.partner_shipping_id, first_sale.partner_shipping_id
        )

    def test_billing_company_names_the_customer(self):
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce",
                "buyer",
                company="WooCommerce company",
                email="buyer@example.com",
            ),
            shipping=self._address_block(
                "WooCommerce", "buyer", company="WooCommerce company"
            ),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        self.assertEqual(sale.partner_id.name, "WooCommerce company")
        self.assertEqual(sale.partner_invoice_id.name, "WooCommerce buyer")
        self.assertEqual(sale.partner_shipping_id.name, "WooCommerce buyer")
        self.assertEqual(sale.partner_shipping_id.parent_id, sale.partner_id)

    def test_contact_with_the_buyer_name_and_addresses_is_the_customer(self):
        customer = self.env["res.partner"].create(
            {
                "name": "WooCommerce buyer",
                "child_ids": [(0, 0, {"name": "WooCommerce contact person"})],
            }
        )
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        self.assertEqual(sale.partner_id, customer)
        self.assertEqual(sale.partner_invoice_id.parent_id, customer)
        self.assertEqual(sale.partner_shipping_id.parent_id, customer)

    def test_contact_of_another_company_with_the_buyer_name_is_not_the_customer(
        self,
    ):
        # The job, as this test, runs as a user no record rule limits
        other_company = self.env["res.company"].create(
            {"name": "WooCommerce group company"}
        )
        other = self.env["res.partner"].create(
            {
                "name": "WooCommerce buyer",
                "company_id": other_company.id,
                "child_ids": [
                    (
                        0,
                        0,
                        {
                            "name": "WooCommerce contact person",
                            "company_id": other_company.id,
                        },
                    )
                ],
            }
        )
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        customer = self._imported_order(order).partner_id
        self.assertNotEqual(customer, other)
        self.assertEqual(customer.name, "WooCommerce buyer")

    def test_contact_with_the_buyer_name_and_no_addresses_is_not_the_customer(self):
        namesake = self.env["res.partner"].create({"name": "WooCommerce buyer"})
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        self.assertNotEqual(sale.partner_id, namesake)
        self.assertEqual(sale.partner_id.name, "WooCommerce buyer")
        self.assertFalse(namesake.child_ids)

    def test_customer_search_by_name_logs_no_error(self):
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        with patch("odoo.osv.expression._logger") as expression_logger:
            self._import_order(order)
        expression_logger.error.assert_not_called()

    def test_two_contacts_with_the_buyer_name_stop_the_import_naming_both(self):
        first, second = self.env["res.partner"].create(
            [
                {
                    "name": "WooCommerce buyer",
                    "child_ids": [(0, 0, {"name": "WooCommerce contact person"})],
                },
                {
                    "name": "WooCommerce buyer",
                    "child_ids": [(0, 0, {"name": "WooCommerce contact person"})],
                },
            ]
        )
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        with self.assertRaises(ValidationError) as error:
            self._import_order(order)
        self.assertEqual(
            error.exception.args[0],
            "2 contacts have the Name WooCommerce buyer, which must belong to one "
            "contact only:\n- %s WooCommerce buyer\n- %s WooCommerce buyer"
            % (first.id, second.id),
        )

    def test_delivery_to_another_name_hangs_from_the_order_customer(self):
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "recipient"),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        self.assertEqual(sale.partner_shipping_id.name, "WooCommerce recipient")
        self.assertEqual(sale.partner_shipping_id.parent_id, sale.partner_id)
        self.assertFalse(
            self.env["res.partner"].search(
                [("name", "=", "WooCommerce recipient"), ("parent_id", "=", False)]
            )
        )

    def test_delivery_to_a_namesake_of_a_contact_hangs_from_the_order_customer(
        self,
    ):
        namesake = self.env["res.partner"].create({"name": "WooCommerce recipient"})
        contact_person = self.env["res.partner"].create(
            {"name": "WooCommerce contact person", "parent_id": namesake.id}
        )
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "recipient"),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        self.assertEqual(sale.partner_shipping_id.parent_id, sale.partner_id)
        self.assertEqual(namesake.child_ids, contact_person)

    def test_known_buyer_with_another_delivery_address_gets_it_under_its_customer(
        self,
    ):
        billing = self._address_block("WooCommerce", "buyer", email="buyer@example.com")
        first_order = self._shop_order(
            30001, billing, self._address_block("WooCommerce", "buyer")
        )
        second_order = self._shop_order(
            30002,
            billing,
            self._address_block(
                "WooCommerce", "buyer", address_1="Carrer de Provença 2"
            ),
        )
        self._import_order(first_order)
        contacts = self._all_contacts()
        self._import_order(second_order)
        first_sale = self._imported_order(first_order)
        second_sale = self._imported_order(second_order)
        self.assertEqual(
            self._all_contacts() - contacts, second_sale.partner_shipping_id
        )
        self.assertEqual(second_sale.partner_shipping_id.street, "Carrer de Provença 2")
        self.assertEqual(second_sale.partner_id, first_sale.partner_id)
        self.assertEqual(
            second_sale.partner_shipping_id.parent_id, first_sale.partner_id
        )

    def test_orders_without_delivery_address_go_to_their_invoice_address(self):
        # What the shop sends for an order without a delivery address (made in
        # its administration, or a cart of virtual products): every field empty
        no_delivery_address = {
            "first_name": "",
            "last_name": "",
            "company": "",
            "address_1": "",
            "address_2": "",
            "city": "",
            "state": "",
            "postcode": "",
            "country": "",
            "phone": "",
        }
        first_order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=no_delivery_address,
        )
        second_order = self._shop_order(
            30002,
            billing=self._address_block(
                "WooCommerce", "other buyer", email="other.buyer@example.com"
            ),
            shipping=no_delivery_address,
        )
        contacts = self._all_contacts()
        self._import_order(first_order)
        self._import_order(second_order)
        first_sale = self._imported_order(first_order)
        second_sale = self._imported_order(second_order)
        self.assertEqual(first_sale.partner_shipping_id, first_sale.partner_invoice_id)
        self.assertEqual(
            second_sale.partner_shipping_id, second_sale.partner_invoice_id
        )
        self.assertEqual(
            self._all_contacts() - contacts,
            first_sale.partner_id
            | first_sale.partner_invoice_id
            | second_sale.partner_id
            | second_sale.partner_invoice_id,
        )

    def test_delivery_address_on_its_second_line_only_is_a_delivery_address(self):
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block(
                "WooCommerce",
                "buyer",
                address_1="",
                address_2="Carrer de Provença 2",
            ),
        )
        self._import_order(order)
        delivery_address = self._imported_order(order).partner_shipping_id
        self.assertEqual(delivery_address.type, "delivery")
        self.assertEqual(delivery_address.street2, "Carrer de Provença 2")

    def test_bound_address_without_parent_is_its_own_customer(self):
        billing = self._address_block("WooCommerce", "buyer", email="buyer@example.com")
        first_order = self._shop_order(
            30001, billing, self._address_block("WooCommerce", "buyer")
        )
        second_order = self._shop_order(
            30002, billing, self._address_block("WooCommerce", "recipient")
        )
        self._import_order(first_order)
        invoice_address = self._imported_order(first_order).partner_invoice_id
        invoice_address.parent_id = False
        self._import_order(second_order)
        second_sale = self._imported_order(second_order)
        self.assertEqual(second_sale.partner_id, invoice_address)
        self.assertEqual(second_sale.partner_shipping_id.parent_id, invoice_address)

    def test_bound_address_without_parent_gives_its_order_its_fiscal_position(self):
        # The only automatic fiscal position is the test's
        self.env["account.fiscal.position"].search([("auto_apply", "=", True)]).write(
            {"auto_apply": False}
        )
        in_spain = self.env["account.fiscal.position"].create(
            {
                "name": "WooCommerce Spain",
                "auto_apply": True,
                "country_id": self.env.ref("base.es").id,
            }
        )
        billing = self._address_block("WooCommerce", "buyer", email="buyer@example.com")
        first_order = self._shop_order(
            30001, billing, self._address_block("WooCommerce", "buyer")
        )
        second_order = self._shop_order(
            30002, billing, self._address_block("WooCommerce", "recipient")
        )
        self._import_order(first_order)
        invoice_address = self._imported_order(first_order).partner_invoice_id
        invoice_address.parent_id = False
        self._import_order(second_order)
        self.assertEqual(
            self._imported_order(second_order).fiscal_position_id, in_spain
        )

    def test_new_customer_of_a_state_odoo_does_not_have_gets_the_rest_of_it(self):
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce",
                "buyer",
                email="buyer@example.com",
                city="Barcelona",
                state="ZZ",
                country="ES",
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        customer = self._imported_order(order).partner_id
        self.assertFalse(customer.state_id)
        self.assertEqual(customer.city, "Barcelona")
        self.assertEqual(customer.country_id, self.env.ref("base.es"))

    def test_imported_order_is_not_imported_again(self):
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        contacts = self._all_contacts()
        result = self._import_order(order)
        self.assertEqual(
            result,
            "The Order %s is already imported -> Update not allowed"
            % sale.display_name,
        )
        self.assertEqual(self._all_contacts(), contacts)
        self.assertEqual(self._imported_order(order), sale)

    def test_second_order_takes_the_customer_from_its_bound_address(self):
        billing = self._address_block("WooCommerce", "buyer", email="buyer@example.com")
        shipping = self._address_block("WooCommerce", "recipient")
        first_order = self._shop_order(30001, billing, shipping)
        second_order = self._shop_order(30002, billing, shipping)
        self._import_order(first_order)
        # A contact with the buyer's name and an address, as a search by
        # name would also find
        self.env["res.partner"].create(
            {
                "name": "WooCommerce buyer",
                "child_ids": [(0, 0, {"name": "WooCommerce contact person"})],
            }
        )
        contacts = self._all_contacts()
        self._import_order(second_order)
        self.assertEqual(self._all_contacts(), contacts)
        first_sale = self._imported_order(first_order)
        second_sale = self._imported_order(second_order)
        self.assertEqual(second_sale.partner_id, first_sale.partner_id)

    def test_second_order_after_the_customer_is_renamed_creates_no_contact(self):
        billing = self._address_block("WooCommerce", "buyer", email="buyer@example.com")
        shipping = self._address_block("WooCommerce", "recipient")
        first_order = self._shop_order(30001, billing, shipping)
        second_order = self._shop_order(30002, billing, shipping)
        self._import_order(first_order)
        first_sale = self._imported_order(first_order)
        first_sale.partner_id.name = "WooCommerce buyer renamed"
        contacts = self._all_contacts()
        self._import_order(second_order)
        self.assertEqual(self._all_contacts(), contacts)
        second_sale = self._imported_order(second_order)
        self.assertEqual(second_sale.partner_id, first_sale.partner_id)

    def test_re_import_with_another_delivery_address_creates_no_contact(self):
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        order["shipping"]["address_1"] = "Carrer de Mallorca 2"
        contacts = self._all_contacts()
        result = self._import_order(order)
        self.assertEqual(
            result,
            "The Order %s is already imported -> Update not allowed"
            % sale.display_name,
        )
        self.assertEqual(self._all_contacts(), contacts)

    def test_re_import_with_another_invoice_address_creates_no_contact(self):
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        order["billing"]["address_1"] = "Carrer de Mallorca 2"
        contacts = self._all_contacts()
        result = self._import_order(order)
        self.assertEqual(
            result,
            "The Order %s is already imported -> Update not allowed"
            % sale.display_name,
        )
        self.assertEqual(self._all_contacts(), contacts)

    def test_re_import_with_a_new_product_links_no_product(self):
        template = self._create_template("WooCommerce product with a SKU")
        template.default_code = "WC-SKU"
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        order["line_items"].append(
            {
                **order["line_items"][0],
                "id": 300012,
                "name": "WooCommerce product with a SKU",
                "product_id": 1002,
                "sku": "WC-SKU",
            }
        )
        result = self._import_order(order)
        self.assertEqual(
            result,
            "The Order %s is already imported -> Update not allowed"
            % sale.display_name,
        )
        self.assertFalse(template.woocommerce_bind_ids)

    def test_new_product_on_two_lines_is_linked_once(self):
        template = self._create_template("WooCommerce product with a SKU")
        template.default_code = "WC-SKU"
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        order["line_items"][0].update(
            {
                "name": "WooCommerce product with a SKU",
                "product_id": 1002,
                "sku": "WC-SKU",
            }
        )
        order["line_items"].append({**order["line_items"][0], "id": 300012})
        self._import_order(order)
        sale = self._imported_order(order)
        self.assertEqual(template.woocommerce_bind_ids.woocommerce_idproduct, 1002)
        self.assertEqual(sale.order_line.product_id, template.product_variant_id)

    def test_order_with_a_deleted_product_links_no_product_and_creates_no_contact(
        self,
    ):
        template = self._create_template("WooCommerce product with a SKU")
        template.default_code = "WC-SKU"
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        order["line_items"][0].update(
            {
                "name": "WooCommerce product with a SKU",
                "product_id": 1002,
                "sku": "WC-SKU",
            }
        )
        order["line_items"].append(
            {
                **order["line_items"][0],
                "id": 300012,
                "name": "WooCommerce deleted product",
                "product_id": 0,
                "sku": "",
            }
        )
        contacts = self._all_contacts()
        with self.assertRaisesRegex(
            ValidationError,
            "The product 'WooCommerce deleted product' in the order has been "
            "deleted on WooCommerce",
        ), self._job_transaction() as commit:
            self._import_order(order)
        commit.assert_not_called()
        self.assertFalse(template.woocommerce_bind_ids)
        self.assertEqual(self._all_contacts(), contacts)

    def test_order_failing_after_its_products_keeps_their_link_and_no_contact(self):
        template = self._create_template("WooCommerce product with a SKU")
        template.default_code = "WC-SKU"
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        order["line_items"][0].update(
            {
                "name": "WooCommerce product with a SKU",
                "product_id": 1002,
                "sku": "WC-SKU",
            }
        )
        # The backend has no shipping product for the shipping line
        order["shipping_lines"] = [
            {"id": 300019, "total": "5.00", "total_tax": "0.00", "taxes": []}
        ]
        contacts = self._all_contacts()
        with self.assertRaisesRegex(
            ValidationError, "Shipping product not found"
        ), self._job_transaction():
            self._import_order(order)
        self.assertEqual(self._all_contacts(), contacts)
        self.assertEqual(template.woocommerce_bind_ids.woocommerce_idproduct, 1002)

    def test_new_customer_without_a_discount_pricelist_keeps_the_default_one(self):
        self.backend.discount_pricelist_id = False
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        customer = self._imported_order(order).partner_id
        # Odoo's default pricelist depends on the contact's country
        contact_in_spain = self.env["res.partner"].create(
            {"name": "WooCommerce contact", "country_id": self.env.ref("base.es").id}
        )
        self.assertEqual(
            customer.property_product_pricelist,
            contact_in_spain.property_product_pricelist,
        )

    def test_new_customer_of_an_order_without_payment_method_keeps_the_default(self):
        default_mode = self.env["account.payment.mode"].create(
            {
                "name": "WooCommerce default mode",
                "bank_account_link": "variable",
                "payment_method_id": self.env.ref(
                    "account.account_payment_method_manual_in"
                ).id,
            }
        )
        self.env["ir.property"]._set_default(
            "customer_payment_mode_id", "res.partner", default_mode, self.env.company
        )
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        order["payment_method"] = ""
        self._import_order(order)
        customer = self._imported_order(order).partner_id
        self.assertEqual(customer.customer_payment_mode_id, default_mode)

    def test_unmapped_payment_method_stops_the_import(self):
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        order["payment_method"] = "paypal"
        with self.assertRaisesRegex(
            ValidationError, "Payment method 'paypal' is not defined on backend"
        ):
            self._import_order(order)

    def test_order_without_payment_method_gets_no_payment_mode(self):
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        order["payment_method"] = ""
        self._import_order(order)
        self.assertFalse(self._imported_order(order).payment_mode_id)


class TestSaleOrderImportVatCheck(WooCommerceSaleOrderImportCase):
    """Orders of a customer whose Tax ID a check of another module refuses,
    that check invented here: the connector depends on no module with one."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.loader = FakeModelLoader(cls.env, cls.__module__)
        cls.loader.backup_registry()
        cls.addClassCleanup(cls.loader.restore_registry)
        from .fake_models import ResPartner

        cls.loader.update_registry((ResPartner,))

    def test_found_customer_whose_vat_odoo_refuses_stops_the_import_naming_it(self):
        customer = self.env["res.partner"].create(
            {
                "name": "WooCommerce buyer",
                "country_id": self.env.ref("base.es").id,
                "child_ids": [(0, 0, {"name": "WooCommerce contact person"})],
            }
        )
        # A Tax ID without the code of the customer's country, which the check
        # refuses, stored by a path that skips Odoo's checks, as a load by SQL
        customer.flush()
        self.env.cr.execute(
            "UPDATE res_partner SET vat = %s WHERE id = %s", ("B12345674", customer.id)
        )
        customer.invalidate_cache(["vat"], customer.ids)
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        with self.assertRaises(ValidationError) as error:
            self._import_order(order)
        self.assertEqual(
            error.exception.args[0],
            "Odoo refuses the Tax ID B12345674 of the customer %s WooCommerce buyer, "
            "which it copies to each new address under the customer. Correct it on "
            "the customer and import the order again." % customer.id,
        )

    def test_found_customer_whose_vat_odoo_accepts_gets_its_order_and_address(self):
        # A Tax ID with the code of the customer's country, which the check accepts
        customer = self.env["res.partner"].create(
            {
                "name": "WooCommerce buyer",
                "country_id": self.env.ref("base.es").id,
                "vat": "ESB12345674",
                "child_ids": [(0, 0, {"name": "WooCommerce contact person"})],
            }
        )
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        sale_order = self._imported_order(order)
        self.assertEqual(sale_order.partner_id, customer)
        self.assertEqual(sale_order.partner_invoice_id.parent_id, customer)
        self.assertEqual(sale_order.partner_invoice_id.vat, "ESB12345674")


class TestSaleOrderConcurrentImport(WooCommerceSaleOrderConcurrentImportCase):
    def test_two_jobs_for_one_new_buyer_create_one_customer(self):
        first_order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        # The same buyer with another address and e-mail: only its name finds
        # its customer
        second_order = self._shop_order(
            30002,
            billing=self._address_block(
                "WooCommerce",
                "buyer",
                address_1="Carrer de Girona 3",
                email="buyer@example.org",
            ),
            shipping=self._address_block(
                "WooCommerce", "buyer", address_1="Carrer de Girona 3"
            ),
        )
        # Only their contacts are imported, which need no product
        first_order["line_items"] = []
        second_order["line_items"] = []
        with self.registry.cursor() as second_cr:
            second_env = self.env(cr=second_cr)
            # The second job reads first: what the first one commits afterwards
            # is not in its snapshot
            self.assertFalse(
                second_env["res.partner"].search([("name", "=", "WooCommerce buyer")])
            )
            with self.registry.cursor() as first_cr:
                self._import_order_contacts(self.env(cr=first_cr), first_order)
            with self.assertRaises(OperationalError) as error, patch(
                "odoo.sql_db._logger"
            ) as sql_logger:
                self._import_order_contacts(second_env, second_order)
            self.assertEqual(error.exception.pgcode, errorcodes.SERIALIZATION_FAILURE)
            sql_logger.error.assert_not_called()
            second_cr.rollback()
        # queue_job runs the second job again
        with self.registry.cursor() as retry_cr:
            self._import_order_contacts(self.env(cr=retry_cr), second_order)
        with self.registry.cursor() as cr:
            env = self.env(cr=cr)
            customer = env["res.partner"].search(
                [("name", "=", "WooCommerce buyer"), ("parent_id", "=", False)]
            )
            self.assertEqual(len(customer), 1)
            invoice_addresses = env["res.partner"].search(
                [("parent_id", "=", customer.id), ("type", "=", "invoice")],
                order="email",
            )
            self.assertEqual(
                invoice_addresses.mapped("email"),
                ["buyer@example.com", "buyer@example.org"],
            )
