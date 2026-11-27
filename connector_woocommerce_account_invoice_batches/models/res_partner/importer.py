# Copyright 2026 NuoBiT Solutions SL - Eric Antones <eantones@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.addons.component.core import Component


class WooCommerceResPartnerImporter(Component):
    _inherit = "woocommerce.res.partner.record.direct.importer"

    def _after_import(self, binding):
        super()._after_import(binding)
        # A contact invoiced by e-mail, as the backend says, needs somebody to
        # receive its invoices: itself, the one value its import mapper cannot
        # give, since it maps before the contact exists. A contact the import
        # finds in Odoo keeps the one it has.
        partner = self.binder_for().unwrap_binding(binding)
        if (
            self.backend_record.invoice_batch_sending_method == "email"
            and partner.invoice_batch_sending_method == "email"
            and not partner.invoice_batch_email_partner_id
        ):
            partner.invoice_batch_email_partner_id = partner
