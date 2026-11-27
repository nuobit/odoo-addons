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
