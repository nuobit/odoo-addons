.. image:: https://img.shields.io/badge/licence-AGPL--3-blue.svg
   :target: http://www.gnu.org/licenses/agpl-3.0-standalone.html
   :alt: License: AGPL-3

=======================
WooCommerce Connector
=======================

* This module works with plugin APG NIF/CIF/NIE Field for WooCommerce.
* https://artprojectgroup.es/plugins-para-woocommerce/wc-apg-nifcifnie-field

Known issues / Roadmap
======================

* The import of an order stops when its NIF finds a customer whose stored VAT
  number Odoo's own check refuses for that customer's country, such as a
  Spanish number written with dots, saved before base_vat was installed or
  by a path that skips its check. The search finds that customer, since it
  compares the numbers without signs, but Odoo copies the customer's VAT
  number to each new address under it and refuses it there: the error names
  the customer and its VAT number. Correcting the customer's VAT number and
  importing the order again imports it.
* The contact's own address hash, which finds a block whose address lost its
  binding, never finds an address that holds a VAT number: this module adds
  the VAT number to that hash twice, and the NIF to the block's hash once, so
  the two never agree, and the import creates another address. The binding's
  key and this hash are to change together.

Bug Tracker
===========

Bugs are tracked on `GitHub Issues
<https://github.com/nuobit/odoo-addons/issues>`_. In case of trouble, please
check there if your issue has already been reported. If you spotted it first,
help us smashing it by providing a detailed and welcomed feedback.

Credits
=======

Contributors
------------

* Kilian Niubo <kniubo@nuobit.com>




