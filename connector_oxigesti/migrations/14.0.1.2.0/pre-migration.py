# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from openupgradelib import openupgrade


@openupgrade.migrate()
def migrate(env, version):
    # The importer had this name written in its code. The column is filled here
    # because the update makes it required.
    env.cr.execute(
        """
        ALTER TABLE oxigesti_backend
        ADD COLUMN IF NOT EXISTS generic_lot_name varchar
        """
    )
    env.cr.execute(
        """
        UPDATE oxigesti_backend
        SET generic_lot_name = '999'
        WHERE generic_lot_name IS NULL
        """
    )
