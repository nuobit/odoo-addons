# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import logging

from openupgradelib import openupgrade

_logger = logging.getLogger(__name__)


@openupgrade.migrate()
def migrate(env, version):
    # The importer told these lots apart only by their name
    backends = env["oxigesti.backend"].with_context(active_test=False).search([])
    for backend in backends:
        lots = (
            env["stock.production.lot"]
            .with_context(active_test=False)
            .search(
                [
                    ("company_id", "=", backend.company_id.id),
                    ("name", "=", backend.generic_lot_name),
                    ("product_id.tracking", "=", "lot"),
                ]
            )
        )
        lots.write({"is_generic": True})
        _logger.info("Backend %s: %s generic lots", backend.id, len(lots))
