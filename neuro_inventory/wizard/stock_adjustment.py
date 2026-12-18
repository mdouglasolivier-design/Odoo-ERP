from odoo import fields, models, _
from odoo.exceptions import UserError, ValidationError


class InventoryStockAdjustment(models.TransientModel):
    _name = "neuro.inventory.adjustment"
    _description = "NEURO Inventory Stock Adjustment"

    product_id = fields.Many2one(
        "product.product",
        string="Product",
        required=True,
        domain=[("is_storable", "=", True)],
    )
    location_id = fields.Many2one(
        "stock.location",
        string="Location",
        required=True,
        domain=[("usage", "in", ["internal", "transit"])],
    )
    lot_id = fields.Many2one(
        "stock.lot",
        string="Lot / Serial Number",
        domain="[('product_id', '=', product_id)]",
    )
    package_id = fields.Many2one("stock.package", string="Package")
    owner_id = fields.Many2one("res.partner", string="Owner")
    counted_quantity = fields.Float(
        string="Counted Quantity",
        required=True,
        digits="Product Unit",
    )

    def action_apply(self):
        self.ensure_one()
        if not self.product_id.is_storable:
            raise ValidationError(_("Only storable products can be adjusted."))
        if self.counted_quantity < 0:
            raise ValidationError(_("Counted quantity cannot be negative."))
        if self.product_id.tracking != "none" and not self.lot_id:
            raise ValidationError(
                _("Select a lot or serial number for a tracked product.")
            )
        if self.product_id.tracking == "none" and self.lot_id:
            raise ValidationError(
                _("A lot or serial number is only valid for a tracked product.")
            )
        if self.lot_id and self.lot_id.product_id != self.product_id:
            raise ValidationError(
                _("The selected lot or serial number belongs to another product.")
            )
        if self.product_id.tracking == "serial" and self.counted_quantity not in (0, 1):
            raise ValidationError(
                _("A serial-numbered product count must be either zero or one.")
            )
        if self.location_id.usage not in ("internal", "transit"):
            raise ValidationError(
                _("Stock can only be adjusted in an internal or transit location.")
            )

        Quant = self.env["stock.quant"].with_context(inventory_mode=True)
        quant_domain = [
            ("product_id", "=", self.product_id.id),
            ("location_id", "=", self.location_id.id),
            ("lot_id", "=", self.lot_id.id or False),
            ("package_id", "=", self.package_id.id or False),
            ("owner_id", "=", self.owner_id.id or False),
        ]
        quant = Quant.search(quant_domain, limit=1)
        if quant:
            quant.inventory_quantity = self.counted_quantity
        else:
            quant = Quant.create(
                {
                    "product_id": self.product_id.id,
                    "location_id": self.location_id.id,
                    "lot_id": self.lot_id.id,
                    "package_id": self.package_id.id,
                    "owner_id": self.owner_id.id,
                    "inventory_quantity": self.counted_quantity,
                }
            )

        action = quant.action_apply_inventory()
        return action or {"type": "ir.actions.act_window_close"}
