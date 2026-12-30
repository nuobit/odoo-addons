# Copyright NuoBiT Solutions - Kilian Niubo <kniubo@nuobit.com>
# Copyright 2026 NuoBiT Solutions SL - Deniz Gallo <dgallo@nuobit.com>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl)

from odoo.addons.component.core import AbstractComponent


class VeloconnectImportMapper(AbstractComponent):
    _name = "veloconnect.import.mapper"
    _inherit = [
        "base.import.mapper",
        "generic.mapper.custom",
        "base.veloconnect.connector",
    ]


class VeloconnectImportMapChild(AbstractComponent):
    _name = "veloconnect.map.child.import"
    _inherit = ["generic.map.child.import.custom", "base.veloconnect.connector"]
