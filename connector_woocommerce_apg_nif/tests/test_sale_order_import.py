# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from unittest.mock import patch

from odoo.exceptions import ValidationError

from odoo.addons.connector_woocommerce.models.res_partner.binder import (
    WooCommerceResPartnerBinder,
)
from odoo.addons.connector_woocommerce.tests.common import (
    WooCommerceSaleOrderImportCase,
)
from odoo.addons.connector_woocommerce_apg_nif.models.res_partner.binder import (
    WooCommerceResPartnerBinder as NifResPartnerBinder,
)

# Valid Spanish fixtures: a person's NIF, a foreigner's NIE and a company's CIF
FIXTURE_NIF = "12345678Z"
FIXTURE_NIE = "X1234567L"
FIXTURE_CIF = "B12345674"


class TestSaleOrderImportNif(WooCommerceSaleOrderImportCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # The backend's company is a Spanish one
        cls.env.company.country_id = cls.env.ref("base.es")

    def _nif(self, nif):
        """The checkout's NIF, as the shop keeps it in the order's meta data."""
        return [{"id": 1, "key": "_billing_nif", "value": nif}]

    def test_new_buyer_gets_its_nif_with_the_country_code(self):
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif(FIXTURE_NIF),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        self.assertEqual(sale.partner_id.vat, "ES12345678Z")
        self.assertEqual(sale.partner_invoice_id.vat, "ES12345678Z")
        self.assertEqual(sale.partner_shipping_id.vat, "ES12345678Z")

    def test_nie_with_a_french_address_gets_the_company_country_code(self):
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce",
                "buyer",
                email="buyer@example.com",
                address_1="Rue de Rivoli 1",
                city="Paris",
                state="",
                postcode="75001",
                country="FR",
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif(FIXTURE_NIE),
        )
        self._import_order(order)
        self.assertEqual(self._imported_order(order).partner_id.vat, "ESX1234567L")

    def test_nie_refused_by_a_country_outside_europe_gets_the_company_s_code(self):
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce",
                "buyer",
                email="buyer@example.com",
                address_1="Bahnhofstrasse 1",
                city="Zürich",
                state="",
                postcode="8001",
                country="CH",
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif(FIXTURE_NIE),
        )
        self._import_order(order)
        self.assertEqual(self._imported_order(order).partner_id.vat, "ESX1234567L")

    def test_nif_billed_outside_europe_is_kept_as_typed(self):
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce",
                "buyer",
                email="buyer@example.com",
                address_1="5th Avenue 1",
                city="New York",
                state="",
                postcode="10001",
                country="US",
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif(FIXTURE_NIF),
        )
        self._import_order(order)
        self.assertEqual(self._imported_order(order).partner_id.vat, "12345678Z")

    def _customer_with_vat(self, vat, name="WooCommerce clinic"):
        return self.env["res.partner"].create(
            {
                "name": name,
                "company_type": "company",
                "country_id": self.env.ref("base.es").id,
                "vat": vat,
            }
        )

    def test_nif_billed_outside_europe_finds_the_customer_stored_with_its_code(
        self,
    ):
        customer = self._customer_with_vat("ES12345678Z")
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce",
                "buyer",
                email="buyer@example.com",
                address_1="5th Avenue 1",
                city="New York",
                state="",
                postcode="10001",
                country="US",
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif(FIXTURE_NIF),
        )
        self._import_order(order)
        self.assertEqual(self._imported_order(order).partner_id, customer)

    def test_nie_billed_outside_europe_is_not_searched_without_its_letter(self):
        # X, the NIE's letter, is no country's code
        self.env["res.partner"].create(
            {"name": "WooCommerce clinic", "vat": "1234567L"}
        )
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce",
                "buyer",
                email="buyer@example.com",
                address_1="5th Avenue 1",
                city="New York",
                state="",
                postcode="10001",
                country="US",
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif(FIXTURE_NIE),
        )
        self._import_order(order)
        self.assertEqual(self._imported_order(order).partner_id.vat, "X1234567L")

    def test_nif_of_an_order_without_billing_country_gets_the_company_s_code(self):
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com", state="", country=""
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif(FIXTURE_NIF),
        )
        self._import_order(order)
        self.assertEqual(self._imported_order(order).partner_id.vat, "ES12345678Z")

    def test_vat_valid_with_the_billing_country_s_code_finds_it_stored_so(self):
        customer = self._customer_with_vat("BE0477472701")
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce",
                "buyer",
                email="buyer@example.com",
                address_1="Rue de la Loi 1",
                city="Bruxelles",
                state="",
                postcode="1000",
                country="BE",
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif("0477472701"),
        )
        self._import_order(order)
        self.assertEqual(self._imported_order(order).partner_id, customer)

    def test_invalid_nif_stops_the_import_with_odoo_s_error(self):
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif("12345678A"),
        )
        with self.assertRaisesRegex(
            ValidationError,
            r"The VAT number \[ES12345678A\] for partner \[WooCommerce buyer\] does "
            "not seem to be valid",
        ):
            # The job's transaction, which the error rolls back
            with self.env.cr.savepoint():
                self._import_order(order)

    def test_invalid_nif_a_contact_holds_stops_the_import_with_odoo_s_error(self):
        # Odoo lets a contact without a country keep any VAT number
        self.env["res.partner"].create(
            {"name": "WooCommerce holder", "vat": "12345678A"}
        )
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif("12345678A"),
        )
        with self.assertRaisesRegex(
            ValidationError,
            r"The VAT number \[ES12345678A\] for partner \[WooCommerce buyer\] does "
            "not seem to be valid",
        ):
            # The job's transaction, which the error rolls back
            with self.env.cr.savepoint():
                self._import_order(order)

    def test_invalid_nif_a_customer_with_an_address_holds_stops_the_import(self):
        # A customer with an address under it that holds the NIF exactly as the
        # import codes it, which the connector's own search for the key would
        # take: Odoo refuses that VAT number, but an API push may store it with
        # Odoo's own context key. The error names the customer the import
        # creates, after the block's company; had the import taken the holder,
        # Odoo would refuse the VAT number the new invoice address gets from
        # it, and name the buyer instead
        self.env["res.partner"].with_context(no_vat_validation=True).create(
            {
                "name": "WooCommerce holder",
                "company_type": "company",
                "vat": "ES12345678A",
                "child_ids": [
                    (0, 0, {"name": "WooCommerce holder address", "type": "invoice"})
                ],
            }
        )
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce",
                "buyer",
                company="WooCommerce clinic",
                email="buyer@example.com",
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif("12345678A"),
        )
        with self.assertRaisesRegex(
            ValidationError,
            r"The VAT number \[ES12345678A\] for partner \[WooCommerce clinic\] does "
            "not seem to be valid",
        ):
            # The job's transaction, which the error rolls back
            with self.env.cr.savepoint():
                self._import_order(order)

    def test_nif_of_signs_only_stops_the_import_with_odoo_s_error(self):
        # Odoo lets a contact without a country keep any VAT number
        self.env["res.partner"].create({"name": "WooCommerce holder", "vat": "."})
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif("-"),
        )
        # The NIF reduced to letters and digits is empty: only the code is left
        with self.assertRaisesRegex(
            ValidationError,
            r"The VAT number \[ES\] for partner \[WooCommerce buyer\] does not seem "
            "to be valid",
        ):
            # The job's transaction, which the error rolls back
            with self.env.cr.savepoint():
                self._import_order(order)

    def test_nif_of_signs_only_billed_outside_europe_stops_the_import(self):
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce",
                "buyer",
                email="buyer@example.com",
                address_1="5th Avenue 1",
                city="New York",
                state="",
                postcode="10001",
                country="US",
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif("-"),
        )
        # Odoo has no check for the United States, where any text passes
        with self.assertRaisesRegex(
            ValidationError,
            r"The VAT number \[-\] for partner \[WooCommerce buyer\] does not seem "
            "to be valid",
        ):
            # The job's transaction, which the error rolls back
            with self.env.cr.savepoint():
                self._import_order(order)

    def test_nif_of_letters_only_billed_outside_europe_stops_the_import(self):
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce",
                "buyer",
                email="buyer@example.com",
                address_1="5th Avenue 1",
                city="New York",
                state="",
                postcode="10001",
                country="US",
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif("N/A"),
        )
        # Odoo has no check for the United States, where any text passes
        with self.assertRaisesRegex(
            ValidationError,
            r"The VAT number \[N/A\] for partner \[WooCommerce buyer\] does not "
            "seem to be valid",
        ):
            # The job's transaction, which the error rolls back
            with self.env.cr.savepoint():
                self._import_order(order)

    def test_nif_invalid_for_both_codes_keeps_the_billing_country_s(self):
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce",
                "buyer",
                email="buyer@example.com",
                address_1="Rue de Rivoli 1",
                city="Paris",
                state="",
                postcode="75001",
                country="FR",
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif("12345678A"),
        )
        with self.assertRaisesRegex(
            ValidationError,
            r"The VAT number \[FR12345678A\] for partner \[WooCommerce buyer\] does "
            "not seem to be valid",
        ):
            # The job's transaction, which the error rolls back
            with self.env.cr.savepoint():
                self._import_order(order)

    def test_a_condition_another_module_adds_to_the_search_holds_with_a_nif(self):
        patient = self.env["res.partner"].create(
            {
                "name": "WooCommerce patient",
                "country_id": self.env.ref("base.es").id,
                "vat": "ES12345678Z",
            }
        )
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif(FIXTURE_NIF),
        )
        search_domain = WooCommerceResPartnerBinder._get_internal_record_domain

        def companies_only(binder, values):
            # A module under the NIF module that searches companies only
            return search_domain(binder, values) + [("is_company", "=", True)]

        with patch.object(
            WooCommerceResPartnerBinder, "_get_internal_record_domain", companies_only
        ):
            self._import_order(order)
        customer = self._imported_order(order).partner_id
        self.assertNotEqual(customer, patient)
        self.assertEqual(customer.name, "WooCommerce buyer")

    def test_a_condition_another_module_passes_to_the_nif_search_holds(self):
        patient = self.env["res.partner"].create(
            {
                "name": "WooCommerce patient",
                "country_id": self.env.ref("base.es").id,
                "vat": "ES12345678Z",
            }
        )
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif(FIXTURE_NIF),
        )
        nif_search_domain = NifResPartnerBinder._get_internal_record_domain

        def companies_only(binder, values):
            # A module over the NIF module that searches companies only
            return nif_search_domain(binder, {**values, "is_company": True})

        with patch.object(
            NifResPartnerBinder, "_get_internal_record_domain", companies_only
        ):
            self._import_order(order)
        customer = self._imported_order(order).partner_id
        self.assertNotEqual(customer, patient)
        self.assertEqual(customer.name, "WooCommerce buyer")

    def test_new_buyer_with_a_nif_gets_the_position_that_requires_one(self):
        self.env["account.fiscal.position"].search([("auto_apply", "=", True)]).write(
            {"auto_apply": False}
        )
        national = self.env["account.fiscal.position"].create(
            {
                "name": "WooCommerce national",
                "auto_apply": True,
                "vat_required": True,
                "country_id": self.env.ref("base.es").id,
            }
        )
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif(FIXTURE_NIF),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        self.assertEqual(sale.partner_id.property_account_position_id, national)
        self.assertEqual(sale.fiscal_position_id, national)

    def test_buyer_billed_in_france_gets_no_position_from_a_spanish_company(self):
        # Production's company has a Spanish VAT number, and so has a buyer
        # with a NIE billed in France: Odoo then reads the customer's own
        # address, in France, where no automatic position applies, and not
        # the delivery address in Spain
        self.env.company.vat = "ESB12345674"
        self.env["account.fiscal.position"].search([("auto_apply", "=", True)]).write(
            {"auto_apply": False}
        )
        self.env["account.fiscal.position"].create(
            {
                "name": "WooCommerce national",
                "auto_apply": True,
                "vat_required": True,
                "country_id": self.env.ref("base.es").id,
            }
        )
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce",
                "buyer",
                email="buyer@example.com",
                address_1="Rue de Rivoli 1",
                city="Paris",
                state="",
                postcode="75001",
                country="FR",
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif(FIXTURE_NIE),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        self.assertEqual(sale.partner_id.vat, "ESX1234567L")
        self.assertFalse(sale.partner_id.property_account_position_id)
        self.assertFalse(sale.fiscal_position_id)

    def test_buyer_billed_in_spain_gets_the_national_position_shipped_abroad(self):
        # With the company's VAT number Spanish, like the buyer's, Odoo reads
        # the customer's own address, in Spain, and not the delivery address
        self.env.company.vat = "ESB12345674"
        self.env["account.fiscal.position"].search([("auto_apply", "=", True)]).write(
            {"auto_apply": False}
        )
        national = self.env["account.fiscal.position"].create(
            {
                "name": "WooCommerce national",
                "auto_apply": True,
                "vat_required": True,
                "country_id": self.env.ref("base.es").id,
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
            meta_data=self._nif(FIXTURE_NIF),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        self.assertEqual(sale.partner_id.property_account_position_id, national)
        self.assertEqual(sale.fiscal_position_id, national)

    def test_customer_found_by_its_nif_keeps_its_values(self):
        customer = self._customer_with_vat("ESB12345674")
        customer.write(
            {
                "user_id": self.salesperson.id,
                "property_payment_term_id": self.immediate_payment.id,
                "property_product_pricelist": self.other_pricelist.id,
            }
        )
        self.backend.salesperson_id = self.env.user
        thirty_days = self.env.ref("account.account_payment_term_30days")
        self.backend.payment_term_id = thirty_days
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "recipient"),
            meta_data=self._nif(FIXTURE_CIF),
        )
        contacts = self._all_contacts()
        self._import_order(order)
        sale = self._imported_order(order)
        self.assertEqual(sale.partner_id, customer)
        # The order takes the backend's values, not the customer's
        self.assertEqual(sale.user_id, self.env.user)
        self.assertEqual(sale.payment_term_id, thirty_days)
        self.assertEqual(sale.pricelist_id, self.discount_pricelist)
        self.assertEqual(
            self._all_contacts() - contacts,
            sale.partner_invoice_id | sale.partner_shipping_id,
        )
        self.assertEqual(sale.partner_invoice_id.parent_id, customer)
        self.assertEqual(sale.partner_shipping_id.parent_id, customer)
        self.assertEqual(customer.name, "WooCommerce clinic")
        self.assertEqual(customer.vat, "ESB12345674")
        self.assertEqual(customer.user_id, self.salesperson)
        self.assertEqual(customer.property_payment_term_id, self.immediate_payment)
        self.assertEqual(customer.property_product_pricelist, self.other_pricelist)

    def test_nif_finds_a_vat_number_stored_without_code(self):
        customer = self._customer_with_vat("B12345674")
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif(FIXTURE_CIF),
        )
        self._import_order(order)
        self.assertEqual(self._imported_order(order).partner_id, customer)

    def test_nif_finds_a_vat_number_stored_with_dashes(self):
        customer = self._customer_with_vat("b-12345674")
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif(FIXTURE_CIF),
        )
        self._import_order(order)
        self.assertEqual(self._imported_order(order).partner_id, customer)

    def test_nif_finds_a_vat_number_stored_with_spaces(self):
        customer = self._customer_with_vat("B 12345674")
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif(FIXTURE_CIF),
        )
        self._import_order(order)
        self.assertEqual(self._imported_order(order).partner_id, customer)

    def test_nif_typed_with_its_code_finds_a_vat_number_stored_without(self):
        customer = self._customer_with_vat("B12345674")
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif("es-b12345674"),
        )
        self._import_order(order)
        self.assertEqual(self._imported_order(order).partner_id, customer)

    def test_found_customer_whose_vat_odoo_refuses_stops_the_import_naming_it(self):
        # A VAT number written with dots, which Odoo refuses for the customer's
        # country, but an API push may store with Odoo's own context key. The
        # NIF finds that customer, and Odoo would refuse its VAT number on the
        # new invoice address it copies it to, naming the address
        customer = (
            self.env["res.partner"]
            .with_context(no_vat_validation=True)
            .create(
                {
                    "name": "WooCommerce clinic",
                    "company_type": "company",
                    "country_id": self.env.ref("base.es").id,
                    "vat": "B12.345.674",
                }
            )
        )
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif(FIXTURE_CIF),
        )
        with self.assertRaises(ValidationError) as error:
            # The job's transaction, which the error rolls back
            with self.env.cr.savepoint():
                self._import_order(order)
        self.assertEqual(
            error.exception.args[0],
            "Odoo refuses the Tax ID B12.345.674 of the customer %s %s, which it "
            "copies to each new address under the customer. Correct it on the "
            "customer and import the order again."
            % (customer.id, customer.display_name),
        )

    def test_contact_of_another_company_with_the_nif_is_not_the_customer(self):
        # The job, as this test, runs as a user no record rule limits
        other_company = self.env["res.company"].create(
            {"name": "WooCommerce group company"}
        )
        other = self.env["res.partner"].create(
            {
                "name": "WooCommerce clinic",
                "company_id": other_company.id,
                "country_id": self.env.ref("base.es").id,
                "vat": "ES12345678Z",
            }
        )
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif(FIXTURE_NIF),
        )
        self._import_order(order)
        customer = self._imported_order(order).partner_id
        self.assertNotEqual(customer, other)
        self.assertEqual(customer.vat, "ES12345678Z")

    def test_vat_number_with_another_country_s_code_is_not_the_customer(self):
        # The same number and letter after a code Odoo has no check for
        other = self._customer_with_vat("US12345678Z")
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif(FIXTURE_NIF),
        )
        self._import_order(order)
        customer = self._imported_order(order).partner_id
        self.assertNotEqual(customer, other)
        self.assertEqual(customer.vat, "ES12345678Z")

    def _contact_lines(self, *contacts):
        """The error's lines for the contacts, as Odoo names each one: a module
        may add to the name, as partner_name_vat adds the Tax ID."""
        return "".join(
            "\n- %s %s" % (contact.id, contact.display_name) for contact in contacts
        )

    def test_two_contacts_with_the_nif_stop_the_import_naming_both(self):
        # Named so that their names sort the other way round from their ids
        first = self._customer_with_vat("B12345674", name="WooCommerce surgery")
        second = self._customer_with_vat("ESB12345674", name="WooCommerce clinic")
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif(FIXTURE_CIF),
        )
        with self.assertRaises(ValidationError) as error:
            self._import_order(order)
        self.assertEqual(
            error.exception.args[0],
            "2 contacts have the Tax ID ESB12345674, which must belong to one "
            "contact only:" + self._contact_lines(first, second),
        )

    def test_three_contacts_with_the_nif_are_all_named(self):
        first = self._customer_with_vat("B12345674", name="WooCommerce clinic")
        second = self._customer_with_vat("ESB12345674", name="WooCommerce surgery")
        third = self._customer_with_vat("B-12345674", name="WooCommerce practice")
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif(FIXTURE_CIF),
        )
        with self.assertRaises(ValidationError) as error:
            self._import_order(order)
        self.assertEqual(
            error.exception.args[0],
            "3 contacts have the Tax ID ESB12345674, which must belong to one "
            "contact only:" + self._contact_lines(first, second, third),
        )

    def test_contact_under_a_company_gives_the_company(self):
        company = self._customer_with_vat("ESB12345674")
        # Odoo gives a company's contacts its VAT number
        person = self.env["res.partner"].create(
            {"name": "WooCommerce contact person", "parent_id": company.id}
        )
        self.assertEqual(person.vat, "ESB12345674")
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif(FIXTURE_CIF),
        )
        self._import_order(order)
        self.assertEqual(self._imported_order(order).partner_id, company)

    def test_customer_found_without_an_address_keeps_none(self):
        customer = self.env["res.partner"].create(
            {"name": "WooCommerce clinic", "vat": "ESB12345674"}
        )
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
            meta_data=self._nif(FIXTURE_CIF),
        )
        self._import_order(order)
        self.assertEqual(self._imported_order(order).partner_id, customer)
        self.assertFalse(customer.street)
        self.assertFalse(customer.city)
        self.assertFalse(customer.country_id)

    def test_order_without_nif_finds_the_customer_by_name(self):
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
        self.assertEqual(self._imported_order(order).partner_id, customer)

    def test_order_without_nif_gets_a_new_customer_without_vat(self):
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        customer = self._imported_order(order).partner_id
        self.assertEqual(customer.name, "WooCommerce buyer")
        self.assertFalse(customer.vat)

    def test_second_order_takes_the_customer_from_its_bound_address(self):
        billing = self._address_block("WooCommerce", "buyer", email="buyer@example.com")
        shipping = self._address_block("WooCommerce", "buyer")
        first_order = self._shop_order(
            30001,
            billing=billing,
            shipping=shipping,
            meta_data=self._nif(FIXTURE_NIF),
        )
        second_order = self._shop_order(
            30002,
            billing=billing,
            shipping=shipping,
            meta_data=self._nif(FIXTURE_NIF),
        )
        self._import_order(first_order)
        # A second contact with the same NIF, as a search would also find
        self._customer_with_vat("12345678Z", name="WooCommerce namesake")
        contacts = self._all_contacts()
        self._import_order(second_order)
        self.assertEqual(self._all_contacts(), contacts)
        first_sale = self._imported_order(first_order)
        second_sale = self._imported_order(second_order)
        self.assertEqual(second_sale.partner_id, first_sale.partner_id)
