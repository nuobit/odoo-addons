# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
# pylint: disable=consider-merging-classes-inherited

from odoo import _, api, models
from odoo.exceptions import ValidationError


class ResPartner(models.Model):
    """A check of the Tax ID that another module adds, as base_vat does: it
    reads the country of the contact's commercial partner, which for an
    address is its customer's."""

    _inherit = "res.partner"

    @api.constrains("vat")
    def _check_vat_country_code(self):
        for partner in self:
            country_code = partner.commercial_partner_id.country_id.code
            if (
                partner.vat
                and country_code
                and not partner.vat.startswith(country_code)
            ):
                raise ValidationError(
                    _("The Tax ID %(vat)s does not start with %(code)s.")
                    % {"vat": partner.vat, "code": country_code}
                )
