# Copyright NuoBiT Solutions - Kilian Niubo <kniubo@nuobit.com>
# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl)
import re

from odoo.exceptions import ValidationError

from odoo.addons.component.core import Component
from odoo.addons.connector.components.mapper import mapping


class WooCommerceResPartnerImportMapper(Component):
    _inherit = "woocommerce.res.partner.import.mapper"

    def _get_country_vat(self, record, country):
        """The NIF of ``record`` with the code of ``country``, refused when it
        is not a VAT number there."""
        partner = self.env["res.partner"]
        vat = partner.fix_eu_vat_number(country.id, record["nif"])
        # Odoo's own check. An unsaved contact is not a company, so it is the
        # offline one: VIES, when the company uses it, is asked only when the
        # customer is created
        customer = partner.new(
            {
                **self.name(record),
                "vat": vat,
                "country_id": country.id,
            }
        )
        # A country Odoo has no check for takes any text. A VAT number without a
        # digit, signs or letters alone, gets Odoo's error there too
        if not re.search("[0-9]", vat):
            raise ValidationError(
                customer._construct_constraint_msg(
                    country.code.lower() if country.code else None
                )
            )
        customer.check_vat()
        return vat

    def _get_vat(self, record):
        """The VAT number of the NIF of ``record``: with the code of its
        country, else with the one of the backend company's. Refused with both,
        the error is the first one's."""
        company_country = self.backend_record.company_id.country_id
        # An order made in the shop's administration may come without a country,
        # or with one Odoo does not have: the company's then. A country code is
        # unique in Odoo.
        country = (
            self.env["res.country"].search([("code", "=", record["country"])])
            or company_country
        )
        try:
            vat = self._get_country_vat(record, country)
        except ValidationError as error:
            try:
                vat = self._get_country_vat(record, company_country)
            except ValidationError:
                raise error from None
        return vat

    @mapping
    def vat(self, record):
        return {"vat": self._get_vat(record)} if record.get("nif") else {}
