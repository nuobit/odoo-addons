# Copyright NuoBiT Solutions - Kilian Niubo <kniubo@nuobit.com>
# Copyright 2025 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl)
from odoo import _
from odoo.exceptions import ValidationError

from odoo.addons.component.core import Component
from odoo.addons.connector.components.mapper import mapping


class WooCommerceResPartnerImportMapper(Component):
    _name = "woocommerce.res.partner.import.mapper"
    _inherit = "woocommerce.import.mapper"

    _apply_on = "woocommerce.res.partner"

    @mapping
    def name(self, record):
        name = record["name"]
        if record["type"] == "customer":
            # TODO: REVIEW: slug for company name?
            name = record["company"] or name
            if not name:
                raise ValidationError(
                    _(
                        "Cannot create the parent partner for %s: %s because neither "
                        "company nor name is set."
                    )
                    % (record["type"], record)
                )
        return {"name": name}

    @mapping
    def parent_id(self, record):
        return {"parent_id": record.get("parent") or None}

    @mapping
    def street(self, record):
        return {"street": record.get("address_1")}

    @mapping
    def street2(self, record):
        return {"street2": record.get("address_2")}

    @mapping
    def city(self, record):
        return {"city": record.get("city")}

    @mapping
    def type(self, record):
        address_type = record["type"]
        if address_type == "billing":
            return {"type": "invoice"}
        elif address_type == "shipping":
            return {"type": "delivery"}
        elif address_type == "customer":
            return {"type": "contact"}
        else:
            raise ValidationError(
                _("Unknown address type '%s' for partner import." % address_type)
            )
        # return {"type": record.get("type")}

    @mapping
    def hash(self, record):
        return {"address_hash": record["hash"]}

    @mapping
    def state_id(self, record):
        state = self.env["res.country.state"].search(
            [
                ("code", "=", record["state"]),
                ("country_id.code", "=", record["country"]),
            ]
        )
        if state:
            return {"state_id": state.id}

    @mapping
    def zip(self, record):
        return {"zip": record.get("postcode")}

    @mapping
    def country_id(self, record):
        country = self.env["res.country"].search([("code", "=", record.get("country"))])
        if country:
            return {"country_id": country.id or None}

    @mapping
    def email(self, record):
        return {"email": record.get("email")}

    @mapping
    def phone(self, record):
        return {"phone": record.get("phone")}

    @mapping
    def company_type(self, record):
        return {"company_type": "company"} if record["type"] == "customer" else {}
