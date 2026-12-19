# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    # The company keeps its trade name on its contact, as Odoo keeps its phone
    # there: two columns that the ORM keeps equal, whatever the company's
    # country. The label stays the company's own: a related field would take
    # the contact's
    trade_name = fields.Char(
        string="Trade Name",
        related="partner_id.comercial",
        store=True,
        readonly=False,
    )
