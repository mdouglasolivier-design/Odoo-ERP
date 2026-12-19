from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class StockCountLine(models.Model):
    _name = "xpat.stock.count.line"
    _description = "Xpat Stock Count Line"
    _order = "sequence, id"
    _check_company_auto = True

    sequence = fields.Integer(default=10)
    session_id = fields.Many2one(
        "xpat.stock.count.session",
        required=True,
        index=True,
        ondelete="cascade",
        check_company=True,
    )
    product_id = fields.Many2one(
        "product.product",
        required=True,
        ondelete="restrict",
        check_company=True,
        domain=[("is_storable", "=", True)],
    )
    location_id = fields.Many2one(
        related="session_id.location_id",
        store=True,
        readonly=True,
        index=True,
    )
    lot_id = fields.Many2one(
        "stock.lot",
        string="Lot / Serial Number",
        ondelete="restrict",
        check_company=True,
        domain="[('product_id', '=', product_id)]",
    )
    package_id = fields.Many2one(
        "stock.package",
        ondelete="restrict",
        check_company=True,
        domain="['|', ('location_id', '=', location_id), ('location_id', '=', False)]",
    )
    owner_id = fields.Many2one("res.partner", check_company=True)
    theoretical_quantity = fields.Float(
        compute="_compute_theoretical_quantity",
        string="On Hand",
        digits="Product Unit",
    )
    counted_quantity = fields.Float(
        string="Counted Quantity",
        digits="Product Unit",
        default=0.0,
    )
    counted = fields.Boolean(string="Counted", default=False)
    difference = fields.Float(
        compute="_compute_difference",
        digits="Product Unit",
    )
    company_id = fields.Many2one(
        related="session_id.company_id",
        store=True,
        readonly=True,
    )

    @api.depends("product_id", "location_id", "lot_id", "package_id", "owner_id")
    def _compute_theoretical_quantity(self):
        Quant = self.env["stock.quant"]
        for line in self:
            if not line.product_id or not line.location_id:
                line.theoretical_quantity = 0.0
                continue
            quants = Quant.search(
                [
                    ("product_id", "=", line.product_id.id),
                    ("location_id", "=", line.location_id.id),
                    ("lot_id", "=", line.lot_id.id or False),
                    ("package_id", "=", line.package_id.id or False),
                    ("owner_id", "=", line.owner_id.id or False),
                ]
            )
            line.theoretical_quantity = sum(quants.mapped("quantity"))

    @api.depends("theoretical_quantity", "counted_quantity", "counted")
    def _compute_difference(self):
        for line in self:
            line.difference = (
                line.counted_quantity - line.theoretical_quantity
                if line.counted
                else 0.0
            )

    @api.constrains("product_id", "lot_id", "counted_quantity")
    def _check_count_line(self):
        for line in self:
            if line.product_id and not line.product_id.is_storable:
                raise ValidationError(_("Only storable products can be counted."))
            if line.lot_id and line.lot_id.product_id != line.product_id:
                raise ValidationError(
                    _("The selected lot or serial number belongs to another product.")
                )
            if line.product_id and line.product_id.tracking != "none" and not line.lot_id:
                raise ValidationError(
                    _("Select a lot or serial number for a tracked product.")
                )
            if line.product_id and line.product_id.tracking == "serial":
                if line.product_id.uom_id.compare(line.counted_quantity, 0) < 0:
                    raise ValidationError(_("Counted quantity cannot be negative."))
                if (
                    line.counted
                    and line.product_id.uom_id.compare(line.counted_quantity, 1) != 0
                    and line.product_id.uom_id.compare(line.counted_quantity, 0) != 0
                ):
                    raise ValidationError(
                        _("A serial-numbered product count must be either zero or one.")
                    )
            elif line.counted and line.counted_quantity < 0:
                raise ValidationError(_("Counted quantity cannot be negative."))
