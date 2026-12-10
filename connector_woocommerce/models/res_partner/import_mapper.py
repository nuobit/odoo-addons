# Copyright NuoBiT Solutions - Kilian Niubo <kniubo@nuobit.com>
# Copyright 2025 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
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
            if name is None:
                raise ValidationError(
                    _(
                        "The WooCommerce order %s has no company and no first or "
                        "last name in its billing details: enter at least one of "
                        "them on the order in WooCommerce and import the order "
                        "again."
                    )
                    % record["order_id"]
                )
        return {"name": name}

    @mapping
    def parent_id(self, record):
        parent = self.env["res.partner"].browse(record.get("parent"))
        # Odoo copies a customer's Tax ID to each new address under it and checks
        # it there (base_vat, with the customer's country). One it refuses,
        # stored before that check or by a path that skips it, stops the import
        # here, naming the customer to correct rather than the address it creates
        try:
            self.env["res.partner"].new(
                {"parent_id": parent.id, "vat": parent.vat}
            )._validate_fields(["vat"])
        except ValidationError:
            raise ValidationError(
                _(
                    "Odoo refuses the Tax ID %(vat)s of the customer %(id)s "
                    "%(name)s, which it copies to each new address under the "
                    "customer. Correct it on the customer and import the order "
                    "again."
                )
                % {"vat": parent.vat, "id": parent.id, "name": parent.display_name}
            ) from None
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

    def _get_sales_values(self, record):
        """The sales values of a customer, which the shop does not have: the
        backend's, and the payment mode of the order's method."""
        return {
            "user_id": self.backend_record.salesperson_id.id,
            "property_payment_term_id": self.backend_record.payment_term_id.id,
            "property_product_pricelist": self.backend_record.discount_pricelist_id.id,
            "customer_payment_mode_id": self.backend_record._get_payment_mode(
                record["payment_method"]
            ).id,
        }

    @mapping
    def sales_values(self, record):
        values = self._get_sales_values(record) if record["type"] == "customer" else {}
        # A value the backend or the order does not have is left out, so the
        # customer keeps the default Odoo gives it
        return {field: value for field, value in values.items() if value}
