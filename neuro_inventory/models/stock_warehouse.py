from odoo import fields, models


class StockWarehouse(models.Model):
    _inherit = "stock.warehouse"

    xpat_inventory_manager_id = fields.Many2one(
        "res.users",
        string="Xpat Inventory Manager",
        check_company=True,
        domain="[('share', '=', False)]",
    )
    xpat_inventory_request_ids = fields.One2many(
        "xpat.inventory.request",
        "warehouse_id",
        string="Inventory Requests",
    )
    xpat_inventory_count_session_ids = fields.One2many(
        "xpat.stock.count.session",
        "warehouse_id",
        string="Count Sessions",
    )
