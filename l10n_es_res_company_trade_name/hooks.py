# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import SUPERUSER_ID, api


def post_init_hook(cr, registry):
    """Make each company's trade name and its contact's one value.

    Odoo computes a stored field that becomes related only when its column is
    new, so the trade names the companies already had stay as they were: a
    value only the company has goes to its contact first, so that it is kept,
    and then every company takes its contact's value, which wins where both
    had one."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    companies = env["res.company"].with_context(active_test=False).search([])
    for company in companies.filtered(
        lambda company: company.trade_name and not company.partner_id.comercial
    ):
        company.partner_id.comercial = company.trade_name
    env.add_to_compute(companies._fields["trade_name"], companies)
    companies.flush_recordset(["trade_name"])
