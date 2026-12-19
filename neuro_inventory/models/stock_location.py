from odoo import fields, models


class StockLocation(models.Model):
    _inherit = "stock.location"

    xpat_zone = fields.Selection(
        [
            ("receiving", "Receiving"),
            ("storage", "Storage"),
            ("picking", "Picking"),
            ("quality", "Quality Control"),
            ("returns", "Returns"),
            ("cold", "Cold Storage"),
            ("secure", "Secure Storage"),
        ],
        string="Xpat Zone",
        help="Operational zone used by Xpat inventory workflows.",
    )
    xpat_requires_cycle_count = fields.Boolean(
        string="Include in Xpat Cycle Counts",
        default=False,
        help="Include this location when planning Xpat stock count sessions.",
    )
