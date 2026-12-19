This glue module makes the trade name of a company (``res_company_trade_name``)
the trade name of its contact (``l10n_es_partner``, the Spanish localization):
writing either one writes the other, as Odoo does with the company's phone. It
installs itself when both modules are installed.

When it is installed, the trade names the companies already have become one: a
trade name only the company has goes to its contact, one only the contact has
goes to the company, and where both have one, the contact's stays.
