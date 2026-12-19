* Every company of the database, Spanish or not, keeps its trade name in the
  Spanish localization's field of its contact, and ``l10n_es_partner`` copies
  it to the contacts under that one, as it does with every company's trade
  name. Once it is filled, Odoo shows those contacts with the trade name in
  parentheses before their names, as ``l10n_es_partner`` does with every
  contact that has one: in lists, selectors and searches, and in the header of
  the printed documents of a company whose *Company Details* are empty. The
  system parameter ``l10n_es_partner.name_pattern`` sets that form for the
  whole database, ``(%(comercial_name)s) %(name)s`` by default; left empty,
  contacts show by their names only.
* A company whose trade name differs from its contact's, which only happens
  after this module was uninstalled by hand and the two were changed apart,
  takes its contact's trade name when the module is installed again: the
  company's own value is lost.
