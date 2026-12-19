from odoo import fields, models


class StockPicking(models.Model):
    _inherit = "stock.picking"

    xpat_inventory_request_id = fields.Many2one(
        "xpat.inventory.request",
        string="Xpat Inventory Request",
        index=True,
        copy=False,
        check_company=True,
        ondelete="restrict",
    )
