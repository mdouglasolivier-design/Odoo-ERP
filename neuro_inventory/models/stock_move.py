from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class StockMove(models.Model):
    _inherit = "stock.move"

    xpat_inventory_request_line_id = fields.Many2one(
        "xpat.inventory.request.line",
        string="Xpat Inventory Request Line",
        index=True,
        copy=False,
        ondelete="restrict",
        check_company=True,
    )

    @api.constrains("product_id", "picking_id", "xpat_inventory_request_line_id")
    def _check_xpat_request_line(self):
        for move in self:
            request_line = move.xpat_inventory_request_line_id
            if not request_line:
                continue
            if move.product_id != request_line.product_id:
                raise ValidationError(
                    _("The stock move product must match its Xpat request line.")
                )
            if (
                move.picking_id
                and move.picking_id.xpat_inventory_request_id
                != request_line.request_id
            ):
                raise ValidationError(
                    _("The stock move and transfer must belong to the same request.")
                )
