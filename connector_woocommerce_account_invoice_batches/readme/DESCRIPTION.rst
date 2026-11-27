This module links the WooCommerce connector with the invoice batches of
``account_invoice_batches``.

The WooCommerce backend gets an **Invoice Batch Sending Method**. The order
import gives it to each new customer and each new invoice address it creates
with an e-mail. An invoice is addressed to its order's invoice address, so it is
sent as that method says. When the method is e-mail, each of those contacts is
its own invoice batch contact, so the invoice goes to the buyer. Delivery
addresses, the new contacts without an e-mail (an order made in the shop's
administration may come without one), and the contacts the import finds already
in Odoo keep their own method.

Odoo installs it by itself when one of the two modules is installed and the
other already is. A database that already has both installs it by hand.
