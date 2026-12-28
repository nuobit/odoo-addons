This module adds a *Generic Lot* checkbox to the lots. It tells apart the lot
that stands in for the real one when nobody has said which it is.

Such a lot holds units of many real lots, so what is true of a real lot, such as
its expiration date, does not apply to it. With the checkbox, other modules can
find it and treat it differently.

Behavior:

* The checkbox shows on the lots of the products tracked by lots, the only ones
  that can have a generic lot.
* Each product can have only one generic lot per company, archived lots
  included.
* A copy of a generic lot is not generic.
