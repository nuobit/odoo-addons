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
* A billing company made only of spaces counts as a company: the order's
  customer gets those spaces as its name, even when the billing details have a
  first or last name, and the import goes on. The company is to count as none,
  as first and last names made only of spaces do.
