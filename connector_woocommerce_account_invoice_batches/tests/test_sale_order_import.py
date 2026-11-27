# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.addons.connector_woocommerce.tests.common import (
    WooCommerceSaleOrderImportCase,
)


class TestSaleOrderImportInvoiceBatches(WooCommerceSaleOrderImportCase):
    def test_new_customer_and_its_invoice_address_get_the_backend_method(self):
        self.backend.invoice_batch_sending_method = "email"
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        customer = sale.partner_id
        self.assertEqual(customer.invoice_batch_sending_method, "email")
        self.assertEqual(customer.invoice_batch_email_partner_id, customer)
        invoice_address = sale.partner_invoice_id
        self.assertEqual(invoice_address.invoice_batch_sending_method, "email")
        self.assertEqual(
            invoice_address.invoice_batch_email_partner_id, invoice_address
        )
        delivery_address = sale.partner_shipping_id
        self.assertEqual(delivery_address.invoice_batch_sending_method, "pdf")
        self.assertFalse(delivery_address.invoice_batch_email_partner_id)

    def test_invoice_made_in_a_batch_is_sent_to_the_order_s_invoice_address(self):
        self.backend.invoice_batch_sending_method = "email"
        # Invoiced as ordered, so that the confirmed order has a line to invoice
        self.template.invoice_policy = "order"
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        batch = self.env["account.invoice.batch"].create(
            {"date": "2026-12-01 10:00:00"}
        )
        invoice = sale.with_context(batch_id=batch.id)._create_invoices()
        self.assertEqual(invoice.partner_id, sale.partner_invoice_id)
        self.assertEqual(invoice.invoice_batch_sending_method, "email")
        self.assertEqual(
            invoice.invoice_batch_email_partner_id, sale.partner_invoice_id
        )

    def test_found_customer_keeps_its_method_and_its_new_invoice_address_gets_it(
        self,
    ):
        self.backend.invoice_batch_sending_method = "email"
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
        self.assertEqual(customer.invoice_batch_sending_method, "pdf")
        self.assertFalse(customer.invoice_batch_email_partner_id)
        invoice_address = sale.partner_invoice_id
        self.assertEqual(invoice_address.invoice_batch_sending_method, "email")
        self.assertEqual(
            invoice_address.invoice_batch_email_partner_id, invoice_address
        )

    def test_new_contacts_with_an_empty_e_mail_keep_their_own_method(self):
        self.backend.invoice_batch_sending_method = "email"
        # An order made in the shop's administration may come without e-mail
        order = self._shop_order(
            30001,
            billing=self._address_block("WooCommerce", "buyer", email=""),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        self.assertEqual(sale.partner_id.invoice_batch_sending_method, "pdf")
        self.assertFalse(sale.partner_id.invoice_batch_email_partner_id)
        self.assertEqual(sale.partner_invoice_id.invoice_batch_sending_method, "pdf")
        self.assertFalse(sale.partner_invoice_id.invoice_batch_email_partner_id)

    def test_backend_without_method_leaves_the_contacts_their_own(self):
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        self.assertEqual(sale.partner_id.invoice_batch_sending_method, "pdf")
        self.assertFalse(sale.partner_id.invoice_batch_email_partner_id)
        self.assertEqual(sale.partner_invoice_id.invoice_batch_sending_method, "pdf")
        self.assertFalse(sale.partner_invoice_id.invoice_batch_email_partner_id)

    def test_backend_s_factura_e_reaches_the_new_contacts_with_no_batch_contact(self):
        self.backend.invoice_batch_sending_method = "signedfacturae"
        order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce", "buyer", email="buyer@example.com"
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(order)
        sale = self._imported_order(order)
        self.assertEqual(sale.partner_id.invoice_batch_sending_method, "signedfacturae")
        self.assertFalse(sale.partner_id.invoice_batch_email_partner_id)
        self.assertEqual(
            sale.partner_invoice_id.invoice_batch_sending_method, "signedfacturae"
        )
        self.assertFalse(sale.partner_invoice_id.invoice_batch_email_partner_id)

    def test_backend_without_method_sets_no_batch_contact_odoo_sends_by_e_mail(self):
        # New contacts are sent by e-mail by default in this database
        self.env["ir.default"].set(
            "res.partner", "invoice_batch_sending_method", "email"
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
        self.assertEqual(sale.partner_id.invoice_batch_sending_method, "email")
        self.assertFalse(sale.partner_id.invoice_batch_email_partner_id)
        self.assertEqual(sale.partner_invoice_id.invoice_batch_sending_method, "email")
        self.assertFalse(sale.partner_invoice_id.invoice_batch_email_partner_id)

    def test_invoice_address_the_import_adopts_keeps_its_own_method(self):
        self.backend.invoice_batch_sending_method = "email"
        # The binder adopts a contact whose own hash is the block's: an invoice
        # address under a customer named after the block's company, with no
        # phone
        first_order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce",
                "buyer",
                company="WooCommerce clinic",
                email="buyer@example.com",
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(first_order)
        invoice_address = self._imported_order(first_order).partner_invoice_id
        # The address is set to be printed and loses its binding: the next
        # order with the same billing block adopts it
        invoice_address.write(
            {
                "invoice_batch_sending_method": "pdf",
                "invoice_batch_email_partner_id": False,
            }
        )
        self.env["woocommerce.res.partner"].search(
            [("odoo_id", "=", invoice_address.id)]
        ).unlink()
        second_order = self._shop_order(
            30002,
            billing=self._address_block(
                "WooCommerce",
                "buyer",
                company="WooCommerce clinic",
                email="buyer@example.com",
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(second_order)
        self.assertEqual(
            self._imported_order(second_order).partner_invoice_id, invoice_address
        )
        self.assertEqual(invoice_address.invoice_batch_sending_method, "pdf")
        self.assertFalse(invoice_address.invoice_batch_email_partner_id)

    def test_invoice_address_the_import_adopts_keeps_its_own_batch_contact(self):
        self.backend.invoice_batch_sending_method = "email"
        # The binder adopts a contact whose own hash is the block's: an invoice
        # address under a customer named after the block's company, with no
        # phone
        first_order = self._shop_order(
            30001,
            billing=self._address_block(
                "WooCommerce",
                "buyer",
                company="WooCommerce clinic",
                email="buyer@example.com",
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(first_order)
        invoice_address = self._imported_order(first_order).partner_invoice_id
        # The address sends its invoices to a person under it and loses its
        # binding: the next order with the same billing block adopts it
        accountant = self.env["res.partner"].create(
            {
                "name": "WooCommerce accountant",
                "parent_id": invoice_address.id,
                "email": "accountant@example.com",
            }
        )
        invoice_address.invoice_batch_email_partner_id = accountant
        self.env["woocommerce.res.partner"].search(
            [("odoo_id", "=", invoice_address.id)]
        ).unlink()
        second_order = self._shop_order(
            30002,
            billing=self._address_block(
                "WooCommerce",
                "buyer",
                company="WooCommerce clinic",
                email="buyer@example.com",
            ),
            shipping=self._address_block("WooCommerce", "buyer"),
        )
        self._import_order(second_order)
        self.assertEqual(
            self._imported_order(second_order).partner_invoice_id, invoice_address
        )
        self.assertEqual(invoice_address.invoice_batch_email_partner_id, accountant)
