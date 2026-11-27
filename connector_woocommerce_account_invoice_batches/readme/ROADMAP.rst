* A default of e-mail that a user saves for the contacts' invoice batch
  sending method also reaches the new contacts without an e-mail, since the
  import gives the backend's method only to a contact with one. When the
  backend's method is e-mail as well, the import then makes each of those
  contacts its own invoice batch contact, which the contact's form would not
  offer, since it has no e-mail: a delivery address, or the customer and the
  invoice address of an order without an e-mail. It is left as it is, since it
  needs such a default, which gives the e-mail method to the contacts without
  an e-mail that a person creates by hand as well.
