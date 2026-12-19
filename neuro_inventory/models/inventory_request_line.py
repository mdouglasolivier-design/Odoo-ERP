from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class InventoryRequestLine(models.Model):
    _name = "xpat.inventory.request.line"
    _description = "Xpat Inventory Request Line"
    _order = "sequence, id"
    _check_company_auto = True

    sequence = fields.Integer(default=10)
    request_id = fields.Many2one(
        "xpat.inventory.request",
        required=True,
        index=True,
        ondelete="cascade",
        check_company=True,
    )
    product_id = fields.Many2one(
        "product.product",
        string="Product",
        required=True,
        ondelete="restrict",
        check_company=True,
        domain=[("is_storable", "=", True)],
    )
    product_uom_id = fields.Many2one(
        "uom.uom",
        string="Unit of Measure",
        required=True,
        compute="_compute_product_uom_id",
        store=True,
        readonly=False,
        precompute=True,
    )
    quantity = fields.Float(
        required=True,
        default=1.0,
        digits="Product Unit",
    )
    move_ids = fields.One2many(
        "stock.move",
        "xpat_inventory_request_line_id",
        string="Stock Moves",
        readonly=True,
    )
    company_id = fields.Many2one(
        related="request_id.company_id",
        store=True,
        readonly=True,
    )

    @api.depends("product_id")
    def _compute_product_uom_id(self):
        for line in self:
            line.product_uom_id = line.product_id.uom_id

    @api.constrains("product_id", "product_uom_id", "quantity")
    def _check_request_line(self):
        for line in self:
            if line.product_id and not line.product_id.is_storable:
                raise ValidationError(_("Only storable products can be requested."))
            if line.product_id and line.product_uom_id:
                if not line.product_uom_id._has_common_reference(line.product_id.uom_id):
                    raise ValidationError(
                        _("The unit of measure must match the product's unit category.")
                    )
                if line.product_uom_id.compare(line.quantity, 0) <= 0:
                    raise ValidationError(_("Requested quantity must be greater than zero."))

