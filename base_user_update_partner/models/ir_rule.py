# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models
from odoo.exceptions import MissingError


class IrRule(models.Model):
    """Key each user's cached record rules by the user's contact.

    Odoo caches a user's record rules already evaluated, so what they read
    through the user's contact is fixed in them. The last part of that
    cache's key comes from ``_compute_domain_context_values``. Clearing that
    cache when the contact changes is not enough: a request still on the old
    contact can cache its rules again before the change commits. With the
    contact in the key, the rules cached for one contact never serve another.
    """

    _inherit = "ir.rule"

    def _get_rules_contact_id(self):
        if self.env.su:
            # No rule applies under sudo, and reading the user there would
            # build this key again, without end
            return None
        try:
            return self.env.user.partner_id.id
        except MissingError:
            # A user this transaction cannot see, deleted in it for instance:
            # as without this module, only a model with rules fails for it
            return None

    def _compute_domain_context_values(self):
        # Odoo's usual hook for this key, ``_compute_domain_keys``, takes only
        # names of context values, and the contact is not one
        yield from super()._compute_domain_context_values()
        yield self._get_rules_contact_id()
