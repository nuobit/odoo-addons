# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models


class MgmtsystemAudit(models.Model):
    _inherit = "mgmtsystem.audit"

    # Contacts without an active Odoo user. The operator is "=?" because the ORM turns
    # a negated "=" into "!=", which would ask for an archived user instead. The domain
    # is a string on purpose: the ORM also applies a list domain when it reads the
    # field, and an external auditor who later gets an Odoo user would disappear from
    # the audits.
    auditor_partner_ids = fields.Many2many(
        comodel_name="res.partner",
        relation="mgmtsystem_audit_auditor_partner_rel",
        column1="audit_id",
        column2="partner_id",
        string="External Auditors",
        domain="['!', ('user_ids.active', '=?', True)]",
    )
