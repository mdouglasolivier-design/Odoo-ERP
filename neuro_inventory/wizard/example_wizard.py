from odoo import fields, models
from odoo.exceptions import UserError


class InventoryAdjustment(models.TransientModel):
    _name = "inventory.adjustment"
    _description = "Inventory Quantity Adjustment"

    item_id = fields.Many2one("inventory.item", required=True, readonly=True)
    new_quantity = fields.Float(
        required=True,
        digits=(16, 2),
    )

    def action_apply(self):
        self.ensure_one()
        if self.new_quantity < 0:
            raise UserError("Quantity cannot be negative.")
        self.item_id.write({"quantity": self.new_quantity})
        return {"type": "ir.actions.act_window_close"}
