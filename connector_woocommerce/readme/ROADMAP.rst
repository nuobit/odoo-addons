* Two buyers who write exactly the same shipping block share one delivery
  address. The import finds a delivery address through its binding, whose key
  is the block's data without the buyer, so the second order takes the delivery
  address imported with the first one, which hangs from the first buyer's
  customer, and shows that customer's name. The second order also gets the
  first customer's fiscal position: Odoo copies a customer's fiscal position to
  its addresses, and takes the delivery address's first. This does not happen
  when the second buyer's VAT number starts with the same EU country code as
  the company's: Odoo then reads the customer's own address. The binding's key
  is to change.
* A block whose address lost its binding is found again by the contact's own
  address hash only when the block's company is its customer's name: the
  contact's hash takes the customer's name where the block's takes the
  company. That hash still reads «Mobile», while the import now writes the
  checkout phone in «Phone»: such a block with a phone is not found either,
  and the import creates another address. The binding's key and this hash are
  to change together.
* A product whose *Woocommerce Enabled* box is unticked after an export's
  batch has selected it and before its own export job runs is exported anyway:
  the batch selects the products when it runs, and the product's job does not
  check the box again. The product is then in WooCommerce with the box
  unticked, which the box's lock otherwise prevents, and later exports skip it
  until the box is ticked again. The form cannot tick it: on a product in
  WooCommerce the box turns read-only as soon as it is ticked, so the tick is
  not saved. An import of the box, or code, ticks it.
* A default value for *Woocommerce Enabled*, set by a user or passed in the
  context by another module, ticks the new products created without a value
  for the box, a duplicated one included: the box is otherwise ticked only by
  hand.
