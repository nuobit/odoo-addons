# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl)

import re

from odoo.addons.component.core import Component


class WooCommerceResPartnerBinder(Component):
    _inherit = "woocommerce.res.partner.binder"

    def _get_internal_record_domain(self, values):
        if "vat" in values:
            # A VAT number is searched by its NIF, in whatever form it is stored:
            # with the country code it is built with, with the company's, or with
            # none. The contacts under a customer have it too, by Odoo's sync
            partner = self.env["res.partner"]
            vat = partner.new({"vat": values["vat"]}).woocommerce_nif
            nif = re.sub("^[A-Z]{2}", "", vat)
            company_vat = partner.fix_eu_vat_number(
                self.backend_record.company_id.country_id.id, nif
            )
            other_values = {key: value for key, value in values.items() if key != "vat"}
            domain = super()._get_internal_record_domain(
                {**other_values, "parent_id": False}
            ) + [("woocommerce_nif", "in", [vat, nif, company_vat])]
        else:
            domain = super()._get_internal_record_domain(values)
        return domain

    def _to_record_from_external_key(self, map_record):
        # The NIF identifies a customer, instead of its name
        if map_record.source["type"] == "customer" and map_record.source.get("nif"):
            partner = self._get_internal_record_alt(
                {"vat": map_record.values(for_create=True)["vat"]}
            )
        else:
            partner = super()._to_record_from_external_key(map_record)
        return partner
