# Copyright NuoBiT Solutions - Kilian Niubo <kniubo@nuobit.com>
# Copyright 2025 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl)

from odoo import _
from odoo.exceptions import ValidationError

from odoo.addons.component.core import Component


class WooCommerceResPartnerBinder(Component):
    _name = "woocommerce.res.partner.binder"
    _inherit = "woocommerce.binder"

    _apply_on = "woocommerce.res.partner"

    external_id = ["type", "hash"]
    internal_id = ["woocommerce_address_type", "woocommerce_address_hash"]

    external_alt_id = ["email", "hash", "type"]
    internal_alt_id = ["address_hash", "type"]

    # def _additional_external_binding_fields(self, external_data, relation):
    #     a=1
    #     return super()._additional_external_binding_fields(
    #         external_data, relation
    #     )

    def _get_internal_record_domain(self, values):
        domain = super()._get_internal_record_domain(values)
        # The import runs as a user no record rule limits: an order takes a
        # contact of its company or a shared one, as Odoo's own order allows
        domain.append(("company_id", "in", [self.backend_record.company_id.id, False]))
        if "name" in values:
            # A customer has its addresses under it
            domain.append(("child_ids", "!=", False))
        return domain

    def _get_internal_record_alt(self, values):
        partners = super()._get_internal_record_alt(values)
        if len(partners) > 1:
            labels = partners.fields_get(list(values), ["string"])
            raise ValidationError(
                _(
                    "%(count)s contacts have the %(field)s %(value)s, which must "
                    "belong to one contact only:"
                )
                % {
                    "count": len(partners),
                    "field": ", ".join(labels[field]["string"] for field in values),
                    "value": ", ".join(values.values()),
                }
                + "".join(
                    "\n- %s %s" % (partner.id, partner.display_name)
                    for partner in partners.sorted("id")
                )
            )
        return partners

    def _to_record_from_external_key(self, map_record):
        # The customer an order is billed to has no binding, so no alternate id:
        # its name finds it
        if map_record.source["type"] == "customer":
            partner = self._get_internal_record_alt(
                {"name": map_record.values(for_create=True)["name"]}
            )
        else:
            partner = super()._to_record_from_external_key(map_record)
        return partner
